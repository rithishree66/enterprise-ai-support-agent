import hashlib
from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.agents import workflow
from backend.automation import jobs
from backend.config import get_settings
from backend.database.db import get_db
from backend.models.tables import (AgentLog, Approval, AuditLog, AutomationRun, Document, MonitoringEvent,
                                   Ticket, User, now)
from backend.monitoring import anomaly
from backend.rag import pipeline
from backend.schemas.api import ChatRequest, Decision, Login, TicketCreate, TicketUpdate
from backend.services import tickets
from backend.utils.security import (admin_only, audit, create_token, current_user, rate_limit,
                                    verify_password)

router = APIRouter(prefix="/api", dependencies=[Depends(rate_limit)])


def as_dict(row, skip=()) -> dict:
    return {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in skip}


def own_ticket(db: Session, ticket_id: int, user: User) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    # same 404 for "missing" and "not yours", so IDs cannot be probed
    if ticket is None or (user.role != "admin" and ticket.user_id != user.id):
        raise HTTPException(404, "Ticket not found")
    return ticket


@router.post("/auth/login")
def login(body: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == body.username))
    if user is None or not verify_password(body.password, user.password_hash):
        audit(db, None, "login_failed", body.username)
        raise HTTPException(401, "Wrong username or password")
    audit(db, user.id, "login")
    return {"token": create_token(user), "role": user.role, "username": user.username}


@router.post("/chat")
def chat(body: ChatRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    state = workflow.run(db, user, body.message, body.create_ticket)
    keys = ("answer", "category", "priority", "intent", "mode", "needs_info", "ticket_id", "approval_id", "steps")
    return {**{k: state.get(k) for k in keys}, "sources": state["hits"]}


@router.post("/tickets", status_code=201)
def create_ticket(body: TicketCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ticket = tickets.create_ticket(db, user, body.description)
    audit(db, user.id, "ticket_created", f"#{ticket.id}")
    return as_dict(ticket)


@router.get("/tickets")
def list_tickets(status: str | None = None, category: str | None = None, q: str | None = None,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Ticket).order_by(Ticket.created_at.desc())
    if user.role != "admin":
        query = query.where(Ticket.user_id == user.id)
    if status:
        query = query.where(Ticket.status == status)
    if category:
        query = query.where(Ticket.category == category)
    if q:
        query = query.where(Ticket.description.icontains(q, autoescape=True))
    return [as_dict(t) for t in db.scalars(query.limit(500))]


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return as_dict(own_ticket(db, ticket_id, user))


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: int, body: TicketUpdate, user: User = Depends(admin_only),
                  db: Session = Depends(get_db)):
    ticket = own_ticket(db, ticket_id, user)
    pending = db.scalar(select(Approval).where(Approval.ticket_id == ticket.id, Approval.status == "Pending"))
    if pending and body.status:
        raise HTTPException(409, "Decide the pending approval first")
    for field in ("priority", "assigned_team"):
        if getattr(body, field):
            setattr(ticket, field, getattr(body, field))
    if body.priority:
        ticket.severity = tickets.SEVERITY[body.priority]
    if body.status:
        tickets.set_status(db, ticket, body.status)
    db.commit()
    audit(db, user.id, "ticket_updated", f"#{ticket.id} {body.model_dump(exclude_none=True)}")
    return as_dict(ticket)


@router.delete("/tickets/{ticket_id}", status_code=204)
def delete_ticket(ticket_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    db.delete(own_ticket(db, ticket_id, user))
    db.commit()
    audit(db, user.id, "ticket_deleted", f"#{ticket_id}")


@router.get("/approvals")
def list_approvals(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [as_dict(a) for a in db.scalars(select(Approval).order_by(Approval.created_at.desc()).limit(100))]


@router.post("/approvals/{approval_id}")
def decide(approval_id: int, body: Decision, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    item = db.scalar(select(Approval).where(Approval.id == approval_id).with_for_update())
    if item is None:
        raise HTTPException(404, "Approval not found")
    if item.status != "Pending":
        raise HTTPException(409, "Already decided")
    if item.requested_by == admin.id:
        raise HTTPException(403, "You cannot approve your own request")
    item.status = "Approved" if body.approve else "Rejected"
    item.decided_by, item.decided_at = admin.id, now()
    result = {"executed": False}
    if body.approve:  # mock executor: no real identity system is connected
        result = {"executed": True, "mock": True, "action": item.action}
    tickets.set_status(db, db.get(Ticket, item.ticket_id), "In Progress" if body.approve else "Closed")
    audit(db, admin.id, f"approval_{item.status.lower()}", f"#{item.id} {item.action}")
    return {**as_dict(item), "result": result}


@router.get("/documents")
def list_documents(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return [as_dict(d, skip=("content",)) for d in db.scalars(select(Document))]


@router.post("/documents", status_code=201)
def upload_document(file: UploadFile, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "File is too large")
    digest = hashlib.sha256(data).hexdigest()
    if db.scalar(select(Document).where(Document.sha256 == digest)):
        raise HTTPException(409, "This file is already uploaded")
    name = (file.filename or "upload").replace("\\", "/").split("/")[-1][:200]
    try:
        content = pipeline.extract_text(name, data)
        if not content:
            raise ValueError("No readable text found in the document")
        doc = Document(filename=name, sha256=digest, content=content, uploaded_by=admin.id)
        db.add(doc)
        db.flush()
        doc.chunk_count = pipeline.index_document(doc.id, name, content)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(400, str(exc))
    db.commit()
    audit(db, admin.id, "document_uploaded", name)
    return as_dict(doc, skip=("content",))


@router.post("/documents/{doc_id}/reindex")
def reindex(doc_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    doc.chunk_count = pipeline.index_document(doc.id, doc.filename, doc.content)
    audit(db, admin.id, "document_reindexed", doc.filename)
    return as_dict(doc, skip=("content",))


@router.delete("/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    pipeline.remove_document(doc.id)
    db.delete(doc)
    db.commit()
    audit(db, admin.id, "document_deleted", doc.filename)


@router.post("/monitoring/refresh")
def refresh_metrics(admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    audit(db, admin.id, "metrics_refreshed")
    return anomaly.refresh(db)


@router.get("/monitoring")
def monitoring(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(MonitoringEvent).order_by(MonitoringEvent.detected_at))
    return [as_dict(r) for r in rows]


@router.get("/monitoring/{event_id}/explain")
def explain_event(event_id: int, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    event = db.get(MonitoringEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    return {"explanation": anomaly.explain(event)}


@router.post("/automation/{name}")
def run_automation(name: str, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    if name not in jobs.JOBS:
        raise HTTPException(404, f"Unknown job. Choose from {', '.join(jobs.JOBS)}")
    audit(db, admin.id, "job_run", name)
    return as_dict(jobs.run_job(db, name, admin.id))


@router.get("/dashboard")
def dashboard(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Ticket)).all()
    done = [(t.resolved_at - t.created_at).total_seconds() / 3600 for t in rows if t.resolved_at]
    runs = db.scalars(select(AutomationRun)).all()
    return {
        "total": len(rows),
        "open": sum(t.status not in ("Resolved", "Closed") for t in rows),
        "resolved": sum(t.status in ("Resolved", "Closed") for t in rows),
        "critical": sum(t.priority == "Critical" for t in rows),
        "avg_resolution_hours": round(sum(done) / len(done), 1) if done else None,
        "by_category": Counter(t.category for t in rows),
        "by_priority": Counter(t.priority for t in rows),
        "daily": dict(sorted(Counter(t.created_at.date().isoformat() for t in rows).items())),
        "anomalies": len(db.scalars(select(MonitoringEvent.id).where(MonitoringEvent.is_anomaly)).all()),
        "automation": Counter(f"{r.name} ({r.status})" for r in runs),
    }


@router.get("/logs/agents")
def agent_logs(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [as_dict(r) for r in db.scalars(select(AgentLog).order_by(AgentLog.id.desc()).limit(100))]


@router.get("/logs/audit")
def audit_logs(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [as_dict(r) for r in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(200))]
