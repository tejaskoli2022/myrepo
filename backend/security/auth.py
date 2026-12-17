"""Argon2id password hashing, HttpOnly session cookies, CSRF verification, and rate limiting."""

from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, Header, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import COOKIE_SECURE, SESSION_TTL_HOURS
from backend.database import get_db
from backend.models import AuditLog, User, UserSession

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

SESSION_COOKIE_NAME = "civicflow_session"
CSRF_COOKIE_NAME = "civicflow_csrf"

STAFF_ROLES = {"operator", "department_officer", "department_manager", "department_staff", "admin"}
ALL_ROLES = {"citizen"} | STAFF_ROLES

# Simple in-memory sliding window login rate limiter (key -> timestamps)
_login_attempts: dict[str, deque[float]] = defaultdict(deque)
LOGIN_WINDOW_SECONDS = 300
MAX_LOGIN_ATTEMPTS_PER_WINDOW = 12


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def check_login_rate_limit(key: str) -> None:
    now = time.monotonic()
    q = _login_attempts[key]
    while q and now - q[0] > LOGIN_WINDOW_SECONDS:
        q.popleft()
    if len(q) >= MAX_LOGIN_ATTEMPTS_PER_WINDOW:
        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Please wait a few minutes before retrying.",
        )


def record_login_attempt(key: str) -> None:
    _login_attempts[key].append(time.monotonic())


def clear_login_attempts(key: str) -> None:
    _login_attempts.pop(key, None)


def create_user_session(db: Session, user: User, response: Response) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=SESSION_TTL_HOURS)

    sess = UserSession(
        session_token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        user_id=user.id,
        expires_at=expires_at,
        created_at=now,
        revoked=False,
    )
    db.add(sess)
    db.commit()

    max_age = SESSION_TTL_HOURS * 3600
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=COOKIE_SECURE,
        max_age=max_age,
        path="/",
    )
    return raw_token, csrf_token


def revoke_session_cookie(db: Session, raw_token: Optional[str], response: Response) -> None:
    if raw_token:
        token_hash = hash_session_token(raw_token)
        sess = db.scalar(select(UserSession).where(UserSession.session_token_hash == token_hash))
        if sess:
            sess.revoked = True
            db.commit()
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


def resolve_session_user(
    db: Session,
    raw_token: Optional[str],
) -> tuple[Optional[User], Optional[UserSession]]:
    if not raw_token:
        return None, None
    token_hash = hash_session_token(raw_token)
    sess = db.scalar(
        select(UserSession).where(
            UserSession.session_token_hash == token_hash,
            UserSession.revoked.is_(False),
        )
    )
    if not sess:
        return None, None
    exp = sess.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp <= datetime.now(timezone.utc):
        return None, None
    user = db.scalar(select(User).where(User.id == sess.user_id, User.is_active.is_(True)))
    if not user:
        return None, None
    return user, sess


def verify_csrf_if_cookie_auth(
    request: Request,
    sess: Optional[UserSession],
    x_csrf_token: Optional[str],
) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    if sess is None:
        return
    if not x_csrf_token or not secrets.compare_digest(x_csrf_token, sess.csrf_token):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
    civicflow_session: Optional[str] = Cookie(default=None),
    x_csrf_token: Optional[str] = Header(default=None, alias="X-CSRF-Token"),
) -> Optional[User]:
    user, sess = resolve_session_user(db, civicflow_session)
    if user and sess:
        verify_csrf_if_cookie_auth(request, sess, x_csrf_token)
    return user


def get_required_user(
    request: Request,
    db: Session = Depends(get_db),
    civicflow_session: Optional[str] = Cookie(default=None),
    x_csrf_token: Optional[str] = Header(default=None, alias="X-CSRF-Token"),
) -> User:
    user, sess = resolve_session_user(db, civicflow_session)
    if not user or not sess:
        raise HTTPException(status_code=401, detail="Authentication required.")
    verify_csrf_if_cookie_auth(request, sess, x_csrf_token)
    return user
