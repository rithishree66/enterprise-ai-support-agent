import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")


def call(method: str, path: str, **kwargs):
    """Calls the backend. On any error it shows a message and stops the page."""
    headers = {}
    if "token" in st.session_state:
        headers["Authorization"] = f"Bearer {st.session_state.token}"
    try:
        res = requests.request(method, f"{API_URL}{path}", headers=headers, timeout=90, **kwargs)
    except requests.RequestException:
        st.error(f"Cannot reach the API at {API_URL}. Is the backend running?")
        st.stop()
    if res.status_code == 401 and "token" in st.session_state:
        st.session_state.clear()
        st.rerun()
    if not res.ok:
        try:
            detail = res.json()["detail"]
        except (ValueError, KeyError):
            detail = res.reason
        st.error(detail if isinstance(detail, str) else "Please check the values you entered.")
        st.stop()
    return res.json() if res.content else None
