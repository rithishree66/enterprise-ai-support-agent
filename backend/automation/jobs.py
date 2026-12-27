import logging

import httpx
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.tables import AutomationRun, MonitoringEvent, Ticket
from backend.rag import pipeline

log = logging.getLogger("easoa")


def send_webhook(payload: dict) -> dict:
    """The URL comes from the environment only, so users cannot point it somewhere else."""
    url = get_settings().webhook_url
    if not url:
        return {"delivered": False, "mock": True, "payload": payload}
    try:
        response = httpx.post(url, json=payload, timeout=5)
        return {"delivered": response.is_success, "status": response.status_code}
    except httpx.HTTPError as exc:
        return {"delivered": False, "error": type(exc).__name__}


def health_check(db: Session) -> dict:
    checks = {}
    for name, probe in [("database", lambda: db.execute(text("SELECT 1"))),
                        ("vector_store", lambda: pipeline.collection().count())]:
        try:
            probe()
            checks[name] = "up"
        except Exception:
            log.exception("health check failed: %s", name)
            checks[name] = "down"
    return checks


def daily_summary(db: Session) -> dict:
    def count(*where):
        return db.scalar(select(func.count()).select_from(Ticket).where(*where))

    return {"total": count(), "open": count(Ticket.status.not_in(["Resolved", "Closed"])),
            "critical_open": count(Ticket.priority == "Critical", Ticket.status.not_in(["Resolved", "Closed"])),
            "simulated_anomalies": db.scalar(select(func.count()).select_from(MonitoringEvent)
                                             .where(MonitoringEvent.is_anomaly))}


def incident_report(db: Session) -> dict:
    rows = db.scalars(select(Ticket).where(Ticket.priority.in_(["Critical", "High"]))
                      .order_by(Ticket.created_at.desc()).limit(20)).all()
    return {"incidents": [{"id": t.id, "summary": t.summary, "priority": t.priority,
                           "status": t.status, "team": t.assigned_team} for t in rows]}


JOBS = {
    "health_check": health_check,
    "daily_summary": daily_summary,
    "incident_report": incident_report,
    "notify_summary": lambda db: send_webhook({"type": "daily_summary", **daily_summary(db)}),
}


def run_job(db: Session, name: str, user_id: int | None = None) -> AutomationRun:
    try:
        result, status = JOBS[name](db), "success"
        if result.get("error") or "down" in result.values():
            status = "failed"
    except KeyError:
        raise
    except Exception as exc:
        db.rollback()
        log.exception("job %s failed", name)
        result, status = {"error": type(exc).__name__}, "failed"
    run = AutomationRun(name=name, triggered_by=user_id, status=status, result=result)
    db.add(run)
    db.commit()
    return run
