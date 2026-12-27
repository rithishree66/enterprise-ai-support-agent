import pandas as pd
import streamlit as st

from components.api import call

st.title("Logs")
agents, audit = st.tabs(["Agent runs", "Audit trail"])
with agents:
    runs = call("GET", "/api/logs/agents")
    if not runs:
        st.info("No agent runs yet.")
    for run in runs[:30]:
        with st.expander(f"{run['created_at'][:19]}  {run['query'][:70]}"):
            st.caption(f"{'Success' if run['success'] else 'Failed'}, {run['duration_ms']:.0f} ms")
            st.table(pd.DataFrame(run["steps"]))
with audit:
    st.dataframe(pd.DataFrame(call("GET", "/api/logs/audit")), hide_index=True, width="stretch")
