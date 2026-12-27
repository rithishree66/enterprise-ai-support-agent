"""Load -> clean -> chunk -> embed -> store in ChromaDB -> search."""
import csv
import hashlib
import io
import logging
import math
import re
from functools import lru_cache

import chromadb
import docx
from pypdf import PdfReader

from backend.config import get_settings

log = logging.getLogger("easoa")
ALLOWED = (".pdf", ".docx", ".txt", ".csv")

# Lines in a document that try to talk to the model instead of the reader
INJECTION = re.compile(
    r"(ignore|disregard|forget).{0,40}(instruction|prompt|rule)|you are now|system prompt|"
    r"reveal.{0,30}(key|password|secret)|act as (an? )?(admin|system)", re.I)


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if not name.endswith(ALLOWED):
        raise ValueError(f"Unsupported file type. Use one of {', '.join(ALLOWED)}")
    try:
        if name.endswith(".pdf"):
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        elif name.endswith(".docx"):
            text = "\n\n".join(p.text for p in docx.Document(io.BytesIO(data)).paragraphs)
        elif name.endswith(".csv"):
            rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
            text = "\n\n".join(". ".join(f"{k}: {v}" for k, v in row.items()) for row in rows)
        else:
            text = data.decode("utf-8-sig")
    except Exception as exc:
        raise ValueError("Could not read the file. It may be damaged.") from exc
    return clean_text(text)


def clean_text(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.replace("\x00", "").splitlines()]
    lines = [line for line in lines if not INJECTION.search(line)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def chunk_text(text: str, size: int = 600, overlap: int = 100) -> list[str]:
    """Pack whole paragraphs together. Only very long paragraphs get sliced."""
    pieces = []
    for para in text.split("\n\n"):
        para = para.strip()
        while len(para) > size:
            pieces.append(para[:size])
            para = para[size - overlap:]
        if para:
            pieces.append(para)

    chunks, current = [], ""
    for piece in pieces:
        if current and len(current) + len(piece) + 2 > size:
            chunks.append(current)
            current = piece
        else:
            current = f"{current}\n\n{piece}" if current else piece
    return chunks + [current] if current else chunks


STOPWORDS = set("a an and are can do does for how i in is it my not of on or the to was what when why with "
                "me we you your our this that be please help".split())


def hashing_embed(texts: list[str]) -> list[list[float]]:
    """Word-hashing vectors. Matches words, not meaning. Only for tests and offline demos."""
    vectors = []
    for text in texts:
        vec = [0.0] * 512
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if word not in STOPWORDS:
                word = word[:-1] if len(word) > 3 and word.endswith("s") else word
                vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 512] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        vectors.append([v / norm for v in vec])
    return vectors


@lru_cache
def _st_model():
    from sentence_transformers import SentenceTransformer  # heavy import, so done lazily
    return SentenceTransformer(get_settings().embedding_model)


def embed(texts: list[str]) -> list[list[float]]:
    if get_settings().embedding_backend == "hashing":
        return hashing_embed(texts)
    return _st_model().encode(texts, normalize_embeddings=True).tolist()


@lru_cache
def collection():
    settings = get_settings()
    client = chromadb.PersistentClient(path=settings.chroma_dir,
                                       settings=chromadb.Settings(anonymized_telemetry=False))
    # separate collection per backend because the vector sizes differ
    return client.get_or_create_collection(f"kb_{settings.embedding_backend.replace('-', '_')}",
                                           configuration={"hnsw": {"space": "cosine"}})


def index_document(doc_id: int, filename: str, text: str) -> int:
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("No readable text found in the document")
    vectors = embed(chunks)
    remove_document(doc_id)
    collection().add(ids=[f"{doc_id}-{i}" for i in range(len(chunks))], documents=chunks, embeddings=vectors,
                     metadatas=[{"doc_id": doc_id, "source": filename} for _ in chunks])
    return len(chunks)


def remove_document(doc_id: int):
    collection().delete(where={"doc_id": doc_id})


def search(query: str, k: int = 3) -> list[dict]:
    if collection().count() == 0:
        return []
    result = collection().query(query_embeddings=embed([query]), n_results=k)
    hits = []
    for text, meta, distance in zip(result["documents"][0], result["metadatas"][0], result["distances"][0]):
        score = round(1 - distance, 3)
        if score >= get_settings().min_similarity:
            hits.append({"source": meta["source"], "passage": text, "score": score})
    return hits
