import pandas as pd
import plotly.express as px
import streamlit as st

from components.api import call

st.title("Monitoring")
st.warning("Simulated data. This is not live infrastructure telemetry.")
if st.button("Generate metrics and detect anomalies"):
    call("POST", "/api/monitoring/refresh")

events = call("GET", "/api/monitoring")
if not events:
    st.info("No data yet. Use the button above.")
    st.stop()

df = pd.DataFrame(events)
df["detected_at"] = pd.to_datetime(df["detected_at"])
df["result"] = df["is_anomaly"].map({True: "Anomaly", False: "Normal"})
metric = st.selectbox("Metric", ["cpu", "memory", "response_ms", "failed_logins", "error_rate", "db_failures"])
fig = px.scatter(df, x="detected_at", y=metric, color="result",
                 color_discrete_map={"Normal": "#9BB8B6", "Anomaly": "#B03A2E"})
st.plotly_chart(fig, width="stretch")

bad = df[df["is_anomaly"]]
st.dataframe(bad[["id", "detected_at", "severity", "action"]], hide_index=True, width="stretch")
if len(bad):
    chosen = st.selectbox("Explain anomaly", bad["id"].tolist())
    st.info(call("GET", f"/api/monitoring/{chosen}/explain")["explanation"])
