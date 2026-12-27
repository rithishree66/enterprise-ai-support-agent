import pandas as pd
import streamlit as st

from components.api import call

st.title("Tickets")

with st.expander("Raise a new ticket"):
    with st.form("new", clear_on_submit=True):
        text = st.text_area("What is the problem?", max_chars=4000)
        if st.form_submit_button("Create ticket"):
            ticket = call("POST", "/api/tickets", json={"description": text})
            st.success(f"Ticket #{ticket['id']} sent to {ticket['assigned_team']}")

col1, col2, col3 = st.columns(3)
search = col1.text_input("Search description")
status = col2.selectbox("Status", ["All", "Open", "Pending Approval", "In Progress", "Resolved", "Closed"])
dates = col3.date_input("Created between", value=[])

params = {"q": search or None, "status": None if status == "All" else status}
rows = call("GET", "/api/tickets", params=params)
if rows and len(dates) == 2:
    rows = [r for r in rows if str(dates[0]) <= r["created_at"][:10] <= str(dates[1])]
if not rows:
    st.info("No tickets match these filters.")
    st.stop()

columns = ["id", "summary", "priority", "status", "assigned_team", "created_at"]
st.dataframe(pd.DataFrame(rows)[columns], hide_index=True, width="stretch")

chosen = st.selectbox("Open ticket", [r["id"] for r in rows])
ticket = next(r for r in rows if r["id"] == chosen)
st.subheader(f"#{ticket['id']}  {ticket['summary']}")
st.write(ticket["description"])
st.write(f"{ticket['category']}, {ticket['priority']} ({ticket['severity']}), team {ticket['assigned_team']}")
if ticket["recurring"]:
    st.warning("Recurring: several similar tickets in the last 7 days.")
if ticket["escalate"]:
    st.warning("Escalation recommended.")

if st.session_state.role == "admin":
    new_status = st.selectbox("Change status", ["Open", "In Progress", "Resolved", "Closed"])
    if st.button("Save status"):
        call("PATCH", f"/api/tickets/{chosen}", json={"status": new_status})
        st.rerun()
    if st.checkbox("I want to delete this ticket") and st.button("Delete ticket"):
        call("DELETE", f"/api/tickets/{chosen}")
        st.rerun()
