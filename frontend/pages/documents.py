import streamlit as st

from components.api import call

st.title("Knowledge documents")
upload = st.file_uploader("Add a document", type=["pdf", "docx", "txt", "csv"])
if upload and st.button("Upload and index"):
    call("POST", "/api/documents", files={"file": (upload.name, upload.getvalue())})
    st.success("Indexed")

docs = call("GET", "/api/documents")
if not docs:
    st.info("No documents yet. Upload one above.")
for doc in docs:
    name, reindex, delete = st.columns([6, 1, 1])
    name.write(f"{doc['filename']} ({doc['chunk_count']} chunks)")
    if reindex.button("Re-index", key=f"r{doc['id']}"):
        call("POST", f"/api/documents/{doc['id']}/reindex")
        st.rerun()
    if delete.button("Delete", key=f"d{doc['id']}"):
        call("DELETE", f"/api/documents/{doc['id']}")
        st.rerun()
