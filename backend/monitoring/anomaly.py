"""SIMULATED metrics only. Nothing here reads real infrastructure."""
import random
from datetime import timedelta

import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import delete

from backend.models.tables import MonitoringEvent, now

FIELDS = ["cpu", "memory", "response_ms", "failed_logins", "error_rate", "db_failures"]
BASE = {"cpu": (40, 8), "memory": (55, 6), "response_ms": (180, 30),
        "failed_logins": (3, 1.5), "error_rate": (1.0, 0.4), "db_failures": (0.5, 0.5)}
SPIKES = {"cpu": 96, "memory": 95, "response_ms": 1500, "failed_logins": 60, "error_rate": 18, "db_failures": 14}
ACTIONS = {
    "cpu": "Check top processes and consider scaling out",
    "memory": "Look for a memory leak and plan a restart (needs approval)",
    "response_ms": "Check slow endpoints and recent deployments",
    "failed_logins": "Possible brute force: review auth logs and lock affected accounts",
    "error_rate": "Read application error logs, consider rollback",
    "db_failures": "Check database health and connection pool limits",
}


def simulate(n: int = 288, anomaly_share: float = 0.05, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    start = now() - timedelta(minutes=5 * n)
    rows = []
    for i in range(n):
        row = {k: round(max(0, rng.gauss(mean, sd)), 2) for k, (mean, sd) in BASE.items()}
        label = rng.random() < anomaly_share
        if label:
            for key in rng.sample(FIELDS, rng.choice([1, 2])):
                row[key] = round(SPIKES[key] * rng.uniform(0.85, 1.1), 2)
        rows.append({**row, "detected_at": start + timedelta(minutes=5 * i), "label": label})
    return rows


def detect(rows: list[dict]) -> list[dict]:
    """A point is flagged if Isolation Forest AND a robust z-score both say it is unusual."""
    data = np.array([[r[f] for f in FIELDS] for r in rows])
    median = np.median(data, axis=0)
    mad = np.median(np.abs(data - median), axis=0) * 1.4826
    z = (data - median) / np.where(mad == 0, 1, mad)
    forest = IsolationForest(contamination=0.08, random_state=42).fit_predict(data)

    results = []
    for row, scores, verdict in zip(rows, z, forest):
        worst = int(np.argmax(scores))  # only high values matter for these metrics
        peak = float(scores[worst])
        flagged = bool(peak > 6 or (verdict == -1 and peak > 4))
        severity = "Normal" if not flagged else "Critical" if peak > 25 else "High" if peak > 12 else "Medium"
        results.append({**row, "is_anomaly": flagged, "severity": severity,
                        "action": ACTIONS[FIELDS[worst]] if flagged else ""})
    return results


def refresh(db, seed: int = 42) -> dict:
    results = detect(simulate(seed=seed))
    db.execute(delete(MonitoringEvent))
    db.add_all([MonitoringEvent(**{k: v for k, v in r.items() if k != "label"}) for r in results])
    db.commit()
    return {"events": len(results), "anomalies": sum(r["is_anomaly"] for r in results), "simulated": True}


def explain(event: MonitoringEvent) -> str:
    if not event.is_anomaly:
        return "This reading is within the usual range."
    high = [f"{f.replace('_', ' ')} was {getattr(event, f)} (typical {BASE[f][0]})"
            for f in FIELDS if getattr(event, f) > BASE[f][0] + 4 * BASE[f][1]]
    return (f"Simulated {event.severity.lower()} anomaly at {event.detected_at:%d %b %H:%M} UTC: "
            f"{'; '.join(high) or 'an unusual combination of values'}. Suggested action: {event.action}.")
