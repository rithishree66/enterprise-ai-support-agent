import streamlit as st

from components.api import call

st.title("Support assistant")
st.session_state.setdefault("history", [])


def ask(message, create_ticket=False):
    result = call("POST", "/api/chat", json={"message": message, "create_ticket": create_ticket})
    st.session_state.history.append((message, result))


for message, result in st.session_state.history:
    st.chat_message("user").write(message)
    with st.chat_message("assistant"):
        st.write(result["answer"])
        if result["sources"]:
            with st.expander("Sources"):
                for hit in result["sources"]:
                    st.caption(f"{hit['source']} (similarity {hit['score']})")
                    st.text(hit["passage"])

history = st.session_state.history
if history and not history[-1][1]["ticket_id"] and not history[-1][1]["needs_info"]:
    if st.button("Not resolved, create a ticket"):
        ask(history[-1][0], create_ticket=True)
        st.rerun()

if prompt := st.chat_input("Describe your problem", max_chars=2000):
    # if we asked for details last time, send both messages together
    if history and history[-1][1]["needs_info"]:
        prompt = f"{history[-1][0]}. {prompt}"[:2000]
    if len(prompt) < 3:
        st.warning("Please type a little more.")
    else:
        ask(prompt)
        st.rerun()
