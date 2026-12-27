"""LangGraph workflow. Each node is one "agent" and they share a single state dict.

classify -> retrieve -> troubleshoot -> (ticket -> (approval)) -> respond
"""
import time
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from backend.models.tables import AgentLog, Approval, User
from backend.rag import pipeline
from backend.services import classifier, llm, tickets


class SupportState(TypedDict, total=False):
    query: str
    create_ticket: bool
    category: str
    priority: str
    intent: str
    action: str | None
    hits: list
    solution: str
    mode: str
    needs_info: bool
    ticket_id: int
    approval_id: int
    answer: str
    steps: list


def step(state: SupportState, agent: str, note: str) -> list:
    return state.get("steps", []) + [{"agent": agent, "note": note}]


def classify(state: SupportState):
    query = state["query"]
    action = classifier.sensitive_action(query)
    category = classifier.categorize(query)
    priority = classifier.prioritize(query)
    intent = "sensitive_action" if action else "incident" if priority == "Critical" else "question"
    return {"action": action, "category": category, "priority": priority, "intent": intent,
            "steps": step(state, "Intent classification", f"{intent}, {category}, {priority}")}


def retrieve(state: SupportState):
    hits = pipeline.search(state["query"])
    return {"hits": hits, "steps": step(state, "Knowledge retrieval", f"{len(hits)} relevant passage(s)")}


def troubleshoot(state: SupportState):
    if state["hits"]:
        solution, mode = llm.generate(state["query"], state["hits"])
        return {"solution": solution, "mode": mode, "needs_info": False,
                "steps": step(state, "Troubleshooting", f"answered ({mode})")}
    vague = len(state["query"].split()) < 5 or state["category"] == "General IT support"
    text = ("Could you tell me which system is affected, what error you see and when it started?"
            if vague else "I could not find this in the knowledge base, so I will not guess at a fix.")
    return {"solution": text, "mode": "none", "needs_info": vague,
            "steps": step(state, "Troubleshooting", "needs more detail" if vague else "no documentation")}


def route(state: SupportState) -> str:
    wants_ticket = state.get("create_ticket") or state["action"] or state["intent"] == "incident"
    return "ticket" if wants_ticket else "respond"


def ticket_agent(state: SupportState, config: RunnableConfig):
    db, user = config["configurable"]["db"], config["configurable"]["user"]
    ticket = tickets.create_ticket(db, user, state["query"])
    note = f"ticket #{ticket.id} to {ticket.assigned_team}"
    if ticket.escalate:
        note += ", escalation recommended"
    return {"ticket_id": ticket.id, "steps": step(state, "Ticket management", note)}


def approval(state: SupportState, config: RunnableConfig):
    """Records the request and stops. Nothing runs until an admin approves it through the API."""
    db, user = config["configurable"]["db"], config["configurable"]["user"]
    request = Approval(requested_by=user.id, ticket_id=state["ticket_id"], action=state["action"])
    db.add(request)
    db.commit()
    tickets.set_status(db, db.get(tickets.Ticket, state["ticket_id"]), "Pending Approval")
    return {"approval_id": request.id,
            "steps": step(state, "Human approval", f"waiting on approval #{request.id}")}


def respond(state: SupportState):
    parts = [state["solution"]]
    if state.get("ticket_id"):
        parts.append(f"I created ticket #{state['ticket_id']}.")
    if state.get("approval_id"):
        parts.append(f"'{state['action'].replace('_', ' ')}' is a sensitive operation. It will not run "
                     f"until an administrator approves request #{state['approval_id']}.")
    elif not state.get("ticket_id") and state["hits"]:
        parts.append("Did this solve it? If not, I can raise a ticket.")
    return {"answer": "\n\n".join(parts), "steps": step(state, "Response generation", "done")}


def build_graph():
    graph = StateGraph(SupportState)
    for name, node in [("classify", classify), ("retrieve", retrieve), ("troubleshoot", troubleshoot),
                       ("ticket", ticket_agent), ("approval", approval), ("respond", respond)]:
        graph.add_node(name, node)
    graph.add_edge(START, "classify")
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "troubleshoot")
    graph.add_conditional_edges("troubleshoot", route, ["ticket", "respond"])
    graph.add_conditional_edges("ticket", lambda s: "approval" if s["action"] else "respond",
                                ["approval", "respond"])
    graph.add_edge("approval", "respond")
    graph.add_edge("respond", END)
    return graph.compile()


GRAPH = build_graph()


def run(db, user: User, query: str, create_ticket: bool = False) -> dict:
    start = time.perf_counter()
    try:
        state = GRAPH.invoke({"query": query, "create_ticket": create_ticket},
                             config={"configurable": {"db": db, "user": user}})
    except Exception as exc:
        db.rollback()
        db.add(AgentLog(user_id=user.id, query=query, steps=[{"agent": "error", "note": type(exc).__name__}],
                        success=False, duration_ms=(time.perf_counter() - start) * 1000))
        db.commit()
        raise
    db.add(AgentLog(user_id=user.id, ticket_id=state.get("ticket_id"), query=query, steps=state["steps"],
                    success=True, duration_ms=(time.perf_counter() - start) * 1000))
    db.commit()
    return state
