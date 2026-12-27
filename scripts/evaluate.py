"""Measures the project on small synthetic datasets and writes docs/EVALUATION.md."""
import csv
import os
import statistics
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/eval.db", CHROMA_DIR=f"{tmp}/chroma",
                  RATE_LIMIT_PER_MINUTE="10000")

from fastapi.testclient import TestClient  # noqa: E402

from backend.agents import workflow  # noqa: E402
from backend.config import get_settings  # noqa: E402
from backend.database.db import Base, SessionLocal, engine  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models.tables import User  # noqa: E402
from backend.monitoring import anomaly  # noqa: E402
from backend.rag import pipeline  # noqa: E402
from backend.services import classifier  # noqa: E402


def read(name):
    with open(ROOT / "data/eval" / name, newline="") as f:
        return list(csv.DictReader(f))


def main():
    Base.metadata.create_all(engine)
    for i, path in enumerate(sorted((ROOT / "data/sample_documents").iterdir()), 1):
        pipeline.index_document(i, path.name, pipeline.extract_text(path.name, path.read_bytes()))

    incidents, questions = read("incidents.csv"), read("questions.csv")
    cat = sum(classifier.categorize(r["description"]) == r["category"] for r in incidents)
    pri = sum(classifier.prioritize(r["description"]) == r["priority"] for r in incidents)

    answerable = [q for q in questions if q["expected_source"]]
    others = [q for q in questions if not q["expected_source"]]
    top1 = sum(bool(h := pipeline.search(q["question"])) and h[0]["source"] == q["expected_source"]
               for q in answerable)
    top3 = sum(q["expected_source"] in [h["source"] for h in pipeline.search(q["question"])] for q in answerable)
    refused = sum(not pipeline.search(q["question"]) for q in others)

    with SessionLocal() as db:
        user = User(username="eval", password_hash="x", employee_id="EVAL")
        db.add(user)
        db.commit()
        ok = 0
        for r in incidents:
            try:
                ok += bool(workflow.run(db, user, r["description"])["answer"])
            except Exception:
                pass

    tp = fp = fn = 0
    for seed in range(5):
        rows = anomaly.detect(anomaly.simulate(seed=seed))
        tp += sum(r["is_anomaly"] and r["label"] for r in rows)
        fp += sum(r["is_anomaly"] and not r["label"] for r in rows)
        fn += sum(r["label"] and not r["is_anomaly"] for r in rows)

    client, times = TestClient(app), []
    for _ in range(100):
        start = time.perf_counter()
        client.get("/health")
        times.append((time.perf_counter() - start) * 1000)

    s = get_settings()
    report = f"""# Evaluation results

Run on {date.today()} with embedding backend `{s.embedding_backend}`, Gemini {"on" if s.google_api_key else "off"}.
All data is synthetic and was written alongside the rules, so these numbers are optimistic.
They are not evidence of performance on real tickets.

| Metric | Result |
|---|---|
| Retrieval hit@1 | {top1}/{len(answerable)} |
| Retrieval hit@3 | {top3}/{len(answerable)} |
| Off-topic questions correctly given no passage | {refused}/{len(others)} |
| Category classification | {cat}/{len(incidents)} |
| Priority classification | {pri}/{len(incidents)} |
| Workflow runs completed without error | {ok}/{len(incidents)} |
| Anomaly precision (5 simulated seeds) | {tp / (tp + fp):.2f} |
| Anomaly recall (5 simulated seeds) | {tp / (tp + fn):.2f} |
| `/health` median response, in-process | {statistics.median(times):.1f} ms |

Answer groundedness is **not measured**. Offline mode quotes the passage directly, and
Gemini answers need manual review against the cited passages.
The injected anomalies are large spikes, which are much easier to catch than gradual drift.
"""
    (ROOT / "docs/EVALUATION.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
