from pathlib import Path

import streamlit as st

from components.api import call

st.set_page_config(page_title="EASOA", layout="wide")
css = (Path(__file__).parent / "assets/style.css").read_text()
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def login_page():
    st.title("Enterprise AI Support")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            result = call("POST", "/api/auth/login", json={"username": username, "password": password})
            st.session_state.update(result)
            st.rerun()


if "token" not in st.session_state:
    st.navigation([st.Page(login_page, title="Log in")]).run()
else:
    pages = [st.Page("pages/chat.py", title="Assistant"), st.Page("pages/tickets.py", title="Tickets")]
    if st.session_state.role == "admin":
        pages += [st.Page(f"pages/{f}.py", title=t) for f, t in [
            ("dashboard", "Dashboard"), ("documents", "Documents"), ("monitoring", "Monitoring"),
            ("operations", "Approvals"), ("logs", "Logs")]]
    page = st.navigation(pages)
    st.sidebar.caption(f"Signed in as {st.session_state.username}")
    if st.sidebar.button("Log out"):
        st.session_state.clear()
        st.rerun()
    page.run()
