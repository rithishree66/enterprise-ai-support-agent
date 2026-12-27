from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.models.tables import Ticket, User, now
from backend.services import classifier

SEVERITY = {"Critical": "SEV1", "High": "SEV2", "Medium": "SEV3", "Low": "SEV4"}


def create_ticket(db: Session, user: User, description: str) -> Ticket:
    category = classifier.categorize(description)
    priority = classifier.prioritize(description)
    since = now() - timedelta(days=7)
    similar = db.scalar(select(func.count()).select_from(Ticket)
                        .where(Ticket.category == category, Ticket.created_at >= since))
    recurring = similar >= 3 and category != "General IT support"
    first_line = " ".join(description.split())
    ticket = Ticket(
        user_id=user.id, employee_id=user.employee_id, description=description,
        summary=f"{category}: {first_line[:120]}", category=category, priority=priority,
        severity=SEVERITY[priority], assigned_team=classifier.TEAMS[category],
        recurring=recurring, escalate=priority == "Critical" or (recurring and priority == "High"),
    )
    db.add(ticket)
    db.commit()
    return ticket


def set_status(db: Session, ticket: Ticket, status: str) -> Ticket:
    ticket.status = status
    ticket.resolved_at = now() if status in ("Resolved", "Closed") else None
    db.commit()
    return ticket
