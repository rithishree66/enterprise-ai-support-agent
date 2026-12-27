import plotly.express as px
import streamlit as st

from components.api import call

st.title("Operations dashboard")
data = call("GET", "/api/dashboard")

cols = st.columns(5)
for col, (label, key) in zip(cols, [("Total", "total"), ("Open", "open"), ("Resolved", "resolved"),
                                    ("Critical", "critical"), ("Anomalies (simulated)", "anomalies")]):
    col.metric(label, data[key])
hours = data["avg_resolution_hours"]
st.caption(f"Average resolution time: {f'{hours} hours' if hours is not None else 'no resolved tickets yet'}")


def bar(values, title):
    if values:
        fig = px.bar(x=list(values), y=list(values.values()), title=title,
                     labels={"x": "", "y": "count"}, color_discrete_sequence=["#1F5F5B"])
        st.plotly_chart(fig, width="stretch")


left, right = st.columns(2)
with left:
    bar(data["by_category"], "Tickets by category")
with right:
    bar(data["by_priority"], "Tickets by priority")
bar(data["daily"], "Tickets per day")
bar(data["automation"], "Automation runs")
