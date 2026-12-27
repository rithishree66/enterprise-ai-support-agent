import hashlib
import hmac
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database.db import get_db
from backend.models.tables import AuditLog, User

log = logging.getLogger("easoa")
bearer = HTTPBearer(auto_error=False)

# If SECRET_KEY is missing we make a random one. Tokens then expire on every restart.
SECRET = get_settings().secret_key or secrets.token_hex(32)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return hmac.compare_digest(check.hex(), digest)


def create_token(user: User) -> str:
    expiry = datetime.now(timezone.utc) + timedelta(minutes=get_settings().token_minutes)
    return jwt.encode({"sub": str(user.id), "exp": expiry}, SECRET, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(401, "Please log in")
    try:
        user_id = int(jwt.decode(creds.credentials, SECRET, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, user_id)  # role is read from the DB, never trusted from the token
    if user is None:
        raise HTTPException(401, "User no longer exists")
    return user


def admin_only(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request):
    """Simple sliding window per client IP. In memory, so it works for one server only."""
    key = f"{request.client.host}:{request.url.path}"
    window, limit = _hits[key], get_settings().rate_limit_per_minute
    current = time.monotonic()
    while window and current - window[0] > 60:
        window.popleft()
    if len(window) >= limit:
        raise HTTPException(429, "Too many requests, try again in a minute")
    window.append(current)


def audit(db: Session, user_id: int | None, action: str, detail: str = ""):
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:300]))
    db.commit()
    log.info("audit user=%s action=%s", user_id, action)
