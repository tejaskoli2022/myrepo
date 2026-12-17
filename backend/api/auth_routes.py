"""Authentication routes: Argon2id registration, login, demo login, logout, and session info."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.core.config import DEMO_MODE
from backend.database import get_db
from backend.models import AuditLog, User
from backend.schemas import DemoLoginRequest, LoginRequest, RegisterRequest
from backend.security.auth import (
    SESSION_COOKIE_NAME,
    check_login_rate_limit,
    clear_login_attempts,
    create_user_session,
    get_optional_user,
    hash_password,
    record_login_attempt,
    revoke_session_cookie,
    verify_password,
)
from backend.services_v2.demo_seed_v2 import ensure_demo_users_and_models

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "department": user.department.name if user.department else None,
        "department_id": user.department_id,
        "is_demo_account": user.is_demo_account,
    }


@router.post("/register", status_code=201)
def register_citizen(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=422, detail="Please enter a valid email address.")

    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    # Never allow public registration as staff or administrator
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="citizen",
        is_active=True,
        is_demo_account=False,
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            event_type="CITIZEN_REGISTERED",
            actor_role="citizen",
            actor_name=email,
            target_id=str(user.id),
            details_json="{}",
        )
    )
    db.commit()
    db.refresh(user)
    _, csrf_token = create_user_session(db, user, response)
    return {"authenticated": True, "user": _serialize_user(user), "csrf_token": csrf_token}


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ensure_demo_users_and_models(db)
    email = payload.email.strip().lower()
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{email}"
    check_login_rate_limit(rate_key)

    user = db.scalar(
        select(User).options(joinedload(User.department)).where(User.email == email)
    )
    now = datetime.now(timezone.utc)

    if user and user.locked_until:
        lu = user.locked_until if user.locked_until.tzinfo else user.locked_until.replace(tzinfo=timezone.utc)
        if lu > now:
            raise HTTPException(status_code=423, detail="Account temporarily locked due to repeated failed logins.")

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_login_attempt(rate_key)
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = now + timedelta(minutes=5)
            db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    user.failed_login_attempts = 0
    user.locked_until = None
    clear_login_attempts(rate_key)
    db.add(
        AuditLog(
            event_type="USER_LOGIN",
            actor_role=user.role,
            actor_name=user.email,
            target_id=str(user.id),
            details_json="{}",
        )
    )
    db.commit()
    _, csrf_token = create_user_session(db, user, response)
    return {"authenticated": True, "user": _serialize_user(user), "csrf_token": csrf_token}


@router.get("/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    if not DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo mode is disabled.")
    ensure_demo_users_and_models(db)
    users = db.scalars(
        select(User)
        .options(joinedload(User.department))
        .where(User.is_demo_account.is_(True), User.is_active.is_(True))
        .order_by(User.id)
    ).all()
    return [_serialize_user(u) for u in users]


@router.post("/demo-login")
def demo_login(
    payload: DemoLoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    if not DEMO_MODE:
        raise HTTPException(status_code=403, detail="Demo login is disabled outside DEMO_MODE.")
    ensure_demo_users_and_models(db)
    email = payload.email.strip().lower()
    user = db.scalar(
        select(User)
        .options(joinedload(User.department))
        .where(User.email == email, User.is_demo_account.is_(True), User.is_active.is_(True))
    )
    if not user:
        raise HTTPException(status_code=404, detail="Demo account not found.")

    db.add(
        AuditLog(
            event_type="DEMO_USER_LOGIN",
            actor_role=user.role,
            actor_name=user.email,
            target_id=str(user.id),
            details_json="{}",
        )
    )
    db.commit()
    _, csrf_token = create_user_session(db, user, response)
    return {"authenticated": True, "user": _serialize_user(user), "csrf_token": csrf_token}


@router.post("/logout")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    civicflow_session: Optional[str] = Cookie(default=None, alias=SESSION_COOKIE_NAME),
):
    revoke_session_cookie(db, civicflow_session, response)
    return {"authenticated": False}


@router.get("/me")
def get_me(user: Optional[User] = Depends(get_optional_user), db: Session = Depends(get_db)):
    if not user:
        return {"authenticated": False, "user": None, "demo_mode": DEMO_MODE}
    user_loaded = db.scalar(select(User).options(joinedload(User.department)).where(User.id == user.id))
    return {
        "authenticated": True,
        "user": _serialize_user(user_loaded or user),
        "demo_mode": DEMO_MODE,
    }


@router.post("/password-reset-request")
def request_password_reset(payload: DemoLoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    db.add(
        AuditLog(
            event_type="PASSWORD_RESET_REQUESTED",
            actor_role="anonymous",
            actor_name=email[:80],
            details_json='{"delivery": "simulated_academic_reset"}',
        )
    )
    db.commit()
    return {
        "message": "If an account exists for that email, reset instructions have been queued (academic placeholder—no external email dispatched)."
    }
