"""Creates demo users, loads sample documents, a few tickets and simulated metrics."""
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from backend.database.db import SessionLocal  # noqa: E402
from backend.models.tables import Document, Ticket, User  # noqa: E402
from backend.monitoring import anomaly  # noqa: E402
from backend.rag import pipeline  # noqa: E402
from backend.services import tickets  # noqa: E402
from backend.utils.security import hash_password  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    admin_pw, user_pw = os.getenv("ADMIN_PASSWORD"), os.getenv("USER_PASSWORD")
    if not admin_pw or not user_pw or min(len(admin_pw), len(user_pw)) < 8:
        sys.exit("Set ADMIN_PASSWORD and USER_PASSWORD (8+ characters) before seeding.")

    with SessionLocal() as db:
        for name, password, role, emp in [("admin", admin_pw, "admin", "EMP001"), ("asha", user_pw, "user", "EMP002")]:
            if not db.scalar(select(User).where(User.username == name)):
                db.add(User(username=name, password_hash=hash_password(password), role=role, employee_id=emp))
        db.commit()
        admin = db.scalar(select(User).where(User.username == "admin"))
        asha = db.scalar(select(User).where(User.username == "asha"))

        for path in sorted((ROOT / "data/sample_documents").iterdir()):
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            doc = db.scalar(select(Document).where(Document.sha256 == digest))
            if not doc:
                doc = Document(filename=path.name, sha256=digest, uploaded_by=admin.id,
                               content=pipeline.extract_text(path.name, data))
                db.add(doc)
                db.flush()
            doc.chunk_count = pipeline.index_document(doc.id, doc.filename, doc.content)
        db.commit()

        if not db.scalar(select(Ticket.id).limit(1)):
            for text in ["The VPN drops every few minutes and I am blocked",
                         "Please install Docker Desktop on my machine",
                         "The payroll portal is down for all users"]:
                tickets.create_ticket(db, asha, text)
        anomaly.refresh(db)
    print("Seed complete. Users: admin, asha")


if __name__ == "__main__":
    main()
