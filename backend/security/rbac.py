"""Server-enforced RBAC dependency shared across all CivicFlow routes."""

from __future__ import annotations

import os
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.security.auth import get_optional_user
from backend.services import log_audit

ROLE_ALIASES = {"department_staff": "department_officer"}


def normalize_role(role: str) -> str:
    r = role.strip().lower()
    return ROLE_ALIASES.get(r, r)


def require_roles(allowed_roles: set[str]):
    """Enforce server-side session authentication and RBAC, logging unauthorized attempts (TC-09)."""
    normalized_allowed = {normalize_role(r) for r in allowed_roles}

    def _dep(
        db: Session = Depends(get_db),
        user: Optional[User] = Depends(get_optional_user),
        x_role: Optional[str] = Header(default=None, alias="X-Role"),
        x_actor: Optional[str] = Header(default=None, alias="X-Actor"),
    ) -> tuple[str, str, Optional[User]]:
        if user is not None:
            role = normalize_role(user.role)
            actor = user.email
        elif os.getenv("CIVICFLOW_TEST_LEGACY_HEADERS") == "1" and x_role is not None:
            role = normalize_role(x_role)
            actor = (x_actor or role).strip()
        else:
            log_audit(
                db,
                event_type="ACCESS_DENIED",
                actor_role="anonymous",
                actor_name="unauthenticated",
                details={"required_roles": sorted(normalized_allowed)},
            )
            db.commit()
            raise HTTPException(
                status_code=401,
                detail="Authentication required. Please sign in to access this workspace.",
            )

        if role not in normalized_allowed:
            log_audit(
                db,
                event_type="ACCESS_DENIED",
                actor_role=role,
                actor_name=actor,
                details={"required_roles": sorted(normalized_allowed)},
            )
            db.commit()
            raise HTTPException(
                status_code=403,
                detail=f"Role '{role}' is not authorized for this operation. Required: {sorted(normalized_allowed)}.",
            )
        return role, actor, user

    return _dep
