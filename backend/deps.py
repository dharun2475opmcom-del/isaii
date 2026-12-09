"""FastAPI dependencies for authentication and role-based access control (RBAC)."""
from typing import Optional, Set
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer

import auth
from database import Database

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def get_db() -> Database:
    from agent import agent
    return agent.db


def get_current_user(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    db: Database = Depends(get_db),
) -> dict:
    """Authenticate the caller via short-lived Bearer JWT access token and live DB check."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    payload = auth.decode_access_token(token)
    if payload is None:
        raise credentials_exception

    user = db.get_user(payload["sub"])
    if user is None:
        raise credentials_exception

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )
    if user.get("must_change_password") and request.url.path not in {
        "/api/auth/me",
        "/api/auth/first-login-password",
    }:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Change your temporary password before using the application.",
        )
    return user


def require_role(*allowed_roles: str):
    """Enforce that the authenticated user's DB role is in allowed_roles."""
    def role_checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            allowed = ", ".join(allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden. Required role: {allowed}",
            )
        return current_user
    return role_checker


require_admin = require_role("admin")
require_manager = require_role("admin", "manager")
require_employee = require_role("admin", "manager", "employee")


def verify_csrf_if_cookie(request: Request):
    """Protect cookie-authenticated refresh/logout endpoints against CSRF."""
    has_refresh_cookie = auth.REFRESH_COOKIE_NAME in request.cookies
    if not has_refresh_cookie:
        return
    cookie_csrf = request.cookies.get(auth.CSRF_COOKIE_NAME, "")
    header_csrf = request.headers.get(auth.CSRF_HEADER_NAME, "")
    if not cookie_csrf or not header_csrf or cookie_csrf != header_csrf:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )


def resolve_employee_id_for_user(db: Database, user: dict) -> Optional[str]:
    if user.get("employee_id"):
        emp = db.get_employee(user["employee_id"])
        if emp:
            return emp["id"]
    emp = db.get_employee_by_email(user.get("email", ""))
    return emp["id"] if emp else None


def get_authorized_project_ids(db: Database, user: dict) -> Optional[Set[str]]:
    """Return None for admin (all projects), or the set of project IDs authorized for manager/employee."""
    if user["role"] == "admin":
        return None
    if user["role"] == "manager":
        return set(db.get_manager_project_ids(user["id"]))
    emp_id = resolve_employee_id_for_user(db, user)
    if not emp_id:
        return set()
    return {t["project_id"] for t in db.get_tasks() if t.get("assignee") == emp_id and t.get("project_id")}


def ensure_project_access(db: Database, user: dict, project_id: str):
    allowed = get_authorized_project_ids(db, user)
    if allowed is not None and project_id not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to access this project.",
        )
