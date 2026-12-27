import streamlit as st

from components.api import call

st.title("Approvals and automation")

pending = [a for a in call("GET", "/api/approvals") if a["status"] == "Pending"]
if not pending:
    st.info("Nothing is waiting for approval.")
for item in pending:
    st.write(f"Request #{item['id']}: {item['action'].replace('_', ' ')} (ticket #{item['ticket_id']})")
    st.text(call("GET", f"/api/tickets/{item['ticket_id']}")["description"])
    yes, no = st.columns(2)
    for col, label, approve in [(yes, "Approve", True), (no, "Reject", False)]:
        if col.button(label, key=f"{label}{item['id']}"):
            call("POST", f"/api/approvals/{item['id']}", json={"approve": approve})
            st.rerun()

st.subheader("Run a job")
job = st.selectbox("Job", ["health_check", "daily_summary", "incident_report", "notify_summary"])
if st.button("Run job"):
    st.json(call("POST", f"/api/automation/{job}"))
