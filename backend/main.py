from datetime import datetime
import os
import re
from typing import Dict, List, Literal, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

import auth
import deps
import email_service
import gemini_service
from agent import AgentError, agent

app = FastAPI(title="WorkBalance API", version="2.0")

_cors_raw = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
_cors_origins = [x.strip() for x in _cors_raw.split(",") if x.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)


@app.exception_handler(AgentError)
async def agent_error(_, e: AgentError):
    return JSONResponse(status_code=e.status, content={"detail": str(e), "errors": e.errors})


# ---- Pydantic schemas ----
class LoginIn(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=1)
    portal: Optional[Literal["employee", "manager", "admin"]] = None


class RefreshIn(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8)


class FirstLoginPasswordIn(BaseModel):
    new_password: str = Field(min_length=8)


class UserCreateIn(BaseModel):
    full_name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    role: Literal["admin", "manager", "employee"] = "employee"
    department: str = ""
    job_title: str = ""
    employee_code: Optional[str] = None
    is_active: bool = True
    managed_project_ids: List[str] = []
    employee_id: Optional[str] = None
    create_employee_profile: bool = False
    skills: List[str] = []
    capacity: float = Field(default=40, gt=0)
    other_hours: float = Field(default=0, ge=0)


class UserUpdateIn(BaseModel):
    full_name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    department: str = ""
    job_title: str = ""
    employee_code: Optional[str] = None
    employee_id: Optional[str] = None
    managed_project_ids: Optional[List[str]] = None


class UserStatusIn(BaseModel):
    is_active: bool


class UserRoleIn(BaseModel):
    role: Literal["admin", "manager", "employee"]
    managed_project_ids: Optional[List[str]] = None


class EmployeeIn(BaseModel):
    name: str = Field(min_length=1)
    email: str = ""
    role: str = ""
    department: str = ""
    experience: str = ""
    skills: List[str]
    capacity: float = Field(gt=0)
    other_hours: float = Field(default=0, ge=0)
    auto_assign: bool = True


class EmployeeProfileUpdateIn(BaseModel):
    skills: Optional[List[str]] = None
    other_hours: Optional[float] = Field(default=None, ge=0)


class TaskIn(BaseModel):
    name: str = Field(min_length=1)
    skill: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    hours: float = Field(gt=0)
    assignee: str = ""
    deadline_days: float = Field(gt=0)
    priority: Literal["High", "Medium", "Low"] = "Medium"
    auto_assign: bool = False


class TaskProgressIn(BaseModel):
    progress: int = Field(ge=0, le=100)
    status: Optional[Literal["open", "in_progress"]] = None
    notes: Optional[str] = None


class ProjectIn(BaseModel):
    name: str = Field(min_length=1)
    client: str = ""
    description: str = ""
    start_date: str = ""
    due_date: str = ""
    status: Literal["active", "completed"] = "active"


class DecisionIn(BaseModel):
    strategy: Optional[str] = None
    overrides: Dict[str, str] = {}
    note: str = ""


class CompleteIn(BaseModel):
    actual_days: float = Field(ge=0)
    actual_hours: float = Field(ge=0)


class SmtpSettingsIn(BaseModel):
    host: str = Field(min_length=1)
    port: int = Field(default=587, gt=0)
    user: str = ""
    password: str = ""
    from_email: str = ""
    use_tls: bool = True


class EmployeeFeedbackIn(BaseModel):
    category: Literal["workload", "support", "schedule", "other"] = "workload"
    subject: str = Field(min_length=2, max_length=160)
    message: str = Field(min_length=4, max_length=2000)


# ---- RBAC scoping helpers ----
def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _is_valid_email(email: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()))


def _enrich_user(db, user: dict) -> dict:
    out = dict(user)
    out.pop("password_hash", None)
    out["managed_project_ids"] = db.get_manager_project_ids(user["id"]) if user["role"] == "manager" else []
    out["employee_id"] = deps.resolve_employee_id_for_user(db, user)
    return out


def _authorized_employees_for_user(db, user: dict) -> List[dict]:
    employees = agent.employees
    if user["role"] == "admin":
        return employees
    if user["role"] == "manager":
        proj_ids = set(db.get_manager_project_ids(user["id"]))
        assigned_emp_ids = {t["assignee"] for t in agent.tasks if t["project_id"] in proj_ids and t.get("assignee")}
        dept = (user.get("department") or "").strip().lower()
        return [
            e for e in employees
            if e["id"] in assigned_emp_ids or (dept and (e.get("department") or "").strip().lower() == dept)
        ]
    emp_id = deps.resolve_employee_id_for_user(db, user)
    return [e for e in employees if e["id"] == emp_id]


def _authorized_tasks_for_user(db, user: dict) -> List[dict]:
    tasks = agent.tasks
    if user["role"] == "admin":
        return tasks
    if user["role"] == "manager":
        proj_ids = set(db.get_manager_project_ids(user["id"]))
        return [t for t in tasks if t["project_id"] in proj_ids]
    emp_id = deps.resolve_employee_id_for_user(db, user)
    return [t for t in tasks if t.get("assignee") == emp_id]


def _validate_project_ids(db, project_ids: List[str]):
    for pid in project_ids:
        if not db.get_project(pid):
            raise HTTPException(status_code=404, detail=f"Project '{pid}' not found")


# ---- Public health ----
@app.get("/api/health")
def health(db=Depends(deps.get_db)):
    db.ping()
    return {
        "status": "ok",
        "gemini_configured": gemini_service.configured(),
        "smtp_configured": email_service.configured(),
        "database": "mongodb",
    }


# ---- Authentication ----
@app.post("/api/auth/login")
def login(body: LoginIn, request: Request, response: Response, db=Depends(deps.get_db)):
    client_ip = request.client.host if request.client else "unknown"
    email = body.email.strip().lower()

    retry_after = auth.login_rate_limiter.check(client_ip, email)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.get_user_by_email(email, include_hash=True)
    if not user or not auth.verify_password(body.password, user["password_hash"]):
        auth.login_rate_limiter.record_failure(client_ip, email)
        auth.record_audit(db, user["id"] if user else None, "login_failed", "user", email, f"Failed login from {client_ip}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user["is_active"]:
        auth.record_audit(db, user["id"], "login_blocked_inactive", "user", user["id"], "Deactivated account login blocked")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    portal_matches_role = user["role"] == body.portal or (body.portal == "manager" and user["role"] == "admin")
    if body.portal and not portal_matches_role:
        auth.record_audit(
            db,
            user["id"],
            "login_portal_mismatch",
            "user",
            user["id"],
            f"Attempted {body.portal} login with {user['role']} account",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"This account is registered as '{user['role']}'. Please use the {user['role'].title()} Login option.",
        )

    auth.login_rate_limiter.record_success(client_ip, email)
    now = _now_iso()
    db.update_user(user["id"], {"last_login_at": now})

    refresh_token = auth.generate_refresh_token()
    csrf_token = auth.generate_csrf_token()
    db.insert_session(
        {
            "id": db.next_id("s"),
            "user_id": user["id"],
            "refresh_token_hash": auth.hash_refresh_token(refresh_token),
            "expires_at": auth.refresh_expiry_iso(),
            "revoked_at": None,
            "created_at": now,
        }
    )
    auth.set_auth_cookies(response, refresh_token, csrf_token)
    auth.record_audit(db, user["id"], "login_success", "user", user["id"], f"Role={user['role']}")

    access_token = auth.create_access_token(user["id"], user["role"])
    fresh_user = db.get_user(user["id"])
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": auth.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _enrich_user(db, fresh_user),
    }


@app.post("/api/auth/refresh")
def refresh_token_endpoint(
    request: Request,
    response: Response,
    body: Optional[RefreshIn] = None,
    db=Depends(deps.get_db),
):
    deps.verify_csrf_if_cookie(request)
    raw_refresh = request.cookies.get(auth.REFRESH_COOKIE_NAME) or (body.refresh_token if body else None)
    if not raw_refresh:
        auth.clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session missing")

    session = db.get_session_by_hash(auth.hash_refresh_token(raw_refresh))
    if not session or session.get("revoked_at") or auth.is_expired_iso(session["expires_at"]):
        if session and not session.get("revoked_at"):
            db.revoke_session(session["id"])
        auth.clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired or revoked")

    user = db.get_user(session["user_id"])
    if not user:
        db.revoke_session(session["id"])
        auth.clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session user")

    if not user["is_active"]:
        db.revoke_user_sessions(user["id"])
        auth.clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    # Rotate refresh token
    db.revoke_session(session["id"])
    new_refresh = auth.generate_refresh_token()
    new_csrf = auth.generate_csrf_token()
    db.insert_session(
        {
            "id": db.next_id("s"),
            "user_id": user["id"],
            "refresh_token_hash": auth.hash_refresh_token(new_refresh),
            "expires_at": auth.refresh_expiry_iso(),
            "revoked_at": None,
            "created_at": _now_iso(),
        }
    )
    auth.set_auth_cookies(response, new_refresh, new_csrf)
    access_token = auth.create_access_token(user["id"], user["role"])
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": auth.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _enrich_user(db, user),
    }


@app.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    body: Optional[RefreshIn] = None,
    db=Depends(deps.get_db),
):
    deps.verify_csrf_if_cookie(request)
    raw_refresh = request.cookies.get(auth.REFRESH_COOKIE_NAME) or (body.refresh_token if body else None)
    if raw_refresh:
        session = db.get_session_by_hash(auth.hash_refresh_token(raw_refresh))
        if session:
            db.revoke_session(session["id"])
            auth.record_audit(db, session["user_id"], "logout", "session", session["id"], "User logged out")
    auth.clear_auth_cookies(response)
    return {"ok": True}


@app.get("/api/auth/me")
def get_me(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    return _enrich_user(db, current_user)


@app.post("/api/auth/change-password")
def change_password(
    body: ChangePasswordIn,
    response: Response,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    full_user = db.get_user(current_user["id"], include_hash=True)
    if not full_user or not auth.verify_password(body.current_password, full_user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if body.current_password == body.new_password:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="New password must differ from current password")

    ok, msg = auth.check_password_strength(body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=msg)

    db.update_user(
        current_user["id"],
        {"password_hash": auth.hash_password(body.new_password), "must_change_password": False},
    )
    db.revoke_user_sessions(current_user["id"])
    auth.clear_auth_cookies(response)
    auth.record_audit(db, current_user["id"], "password_changed", "user", current_user["id"], "Password updated and sessions revoked")
    return {"ok": True, "message": "Password changed. Please log in again."}


@app.post("/api/auth/first-login-password")
def first_login_password(
    body: FirstLoginPasswordIn,
    response: Response,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    user = db.get_user(current_user["id"], include_hash=True)
    if not user or not user["must_change_password"]:
        raise HTTPException(status_code=409, detail="No temporary password change is required.")
    if auth.verify_password(body.new_password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="New password must differ from the temporary password.",
        )

    ok, msg = auth.check_password_strength(body.new_password)
    if not ok:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=msg)

    db.update_user(
        user["id"],
        {"password_hash": auth.hash_password(body.new_password), "must_change_password": False},
    )
    db.revoke_user_sessions(user["id"])
    auth.clear_auth_cookies(response)
    auth.record_audit(
        db,
        user["id"],
        "temporary_password_changed",
        "user",
        user["id"],
        "Employee replaced their temporary password",
    )
    return {"ok": True, "message": "Password changed. Please sign in again."}


# ---- User Management (Admin only) ----
@app.get("/api/users")
def list_users(
    role: Optional[Literal["admin", "manager", "employee"]] = None,
    is_active: Optional[bool] = None,
    q: Optional[str] = Query(default=None),
    current_user: dict = Depends(deps.require_admin),
    db=Depends(deps.get_db),
):
    users = db.get_users(role=role, is_active=is_active)
    if q:
        needle = q.strip().lower()
        users = [
            u for u in users
            if needle in u["full_name"].lower()
            or needle in u["email"].lower()
            or needle in (u.get("department") or "").lower()
            or needle in (u.get("job_title") or "").lower()
        ]
    return [_enrich_user(db, u) for u in users]


@app.get("/api/users/{user_id}")
def get_user_detail(user_id: str, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    user = db.get_user(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return _enrich_user(db, user)


@app.post("/api/users", status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreateIn, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    email = body.email.strip().lower()
    if db.get_user_by_email(email):
        raise HTTPException(status_code=409, detail="Email is already registered")

    ok, msg = auth.check_password_strength(body.password)
    if not ok:
        raise HTTPException(status_code=422, detail=msg)

    if body.managed_project_ids:
        _validate_project_ids(db, body.managed_project_ids)

    emp_id = body.employee_id
    created_profile = False
    if emp_id:
        if not db.get_employee(emp_id):
            raise HTTPException(status_code=404, detail="Linked employee not found")
    elif body.role == "employee":
        existing_emp = db.get_employee_by_email(email)
        if existing_emp:
            emp_id = existing_emp["id"]
        else:
            reg = agent.register_employee(
                {
                    "name": body.full_name,
                    "email": email,
                    "role": body.job_title or body.role.title(),
                    "department": body.department,
                    "skills": body.skills,
                    "capacity": body.capacity,
                    "other_hours": body.other_hours,
                },
                auto_assign=False,
            )
            emp_id = reg["employee"]["id"]
            created_profile = True
    elif body.create_employee_profile:
        reg = agent.register_employee(
            {
                "name": body.full_name,
                "email": email,
                "role": body.job_title or body.role.title(),
                "department": body.department,
                "skills": body.skills,
                "capacity": body.capacity,
                "other_hours": body.other_hours,
            },
            auto_assign=False,
        )
        emp_id = reg["employee"]["id"]
        created_profile = True
    else:
        existing_emp = db.get_employee_by_email(email)
        if existing_emp:
            emp_id = existing_emp["id"]

    now = _now_iso()
    try:
        created = db.insert_user(
            {
                "id": db.next_id("u"),
                "full_name": body.full_name,
                "email": email,
                "password_hash": auth.hash_password(body.password),
                "role": body.role,
                "department": body.department,
                "job_title": body.job_title,
                "employee_code": body.employee_code,
                "employee_id": emp_id,
                "is_active": body.is_active,
                "created_at": now,
                "updated_at": now,
                "last_login_at": None,
            }
        )
    except Exception as exc:
        if created_profile:
            db.delete_employee(emp_id)
            agent.touch()
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(status_code=409, detail="Duplicate email or employee code")
        raise

    if body.role == "manager" and body.managed_project_ids:
        db.set_manager_projects(created["id"], body.managed_project_ids)

    auth.record_audit(
        db,
        current_user["id"],
        "user_created",
        "user",
        created["id"],
        f"Created {created['role']} account for {created['email']}",
    )
    return _enrich_user(db, created)


@app.put("/api/users/{user_id}")
def update_user(user_id: str, body: UserUpdateIn, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    existing = db.get_user(user_id)
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")

    email = body.email.strip().lower()
    other = db.get_user_by_email(email)
    if other and other["id"] != user_id:
        raise HTTPException(status_code=409, detail="Email is already used by another account")

    if body.employee_id and not db.get_employee(body.employee_id):
        raise HTTPException(status_code=404, detail="Linked employee not found")

    if body.managed_project_ids is not None:
        _validate_project_ids(db, body.managed_project_ids)

    try:
        updated = db.update_user(
            user_id,
            {
                "full_name": body.full_name,
                "email": email,
                "department": body.department,
                "job_title": body.job_title,
                "employee_code": body.employee_code,
                "employee_id": body.employee_id if body.employee_id is not None else existing.get("employee_id"),
            },
        )
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(status_code=409, detail="Duplicate email or employee code")
        raise

    if existing["role"] == "manager" and body.managed_project_ids is not None:
        db.set_manager_projects(user_id, body.managed_project_ids)

    auth.record_audit(db, current_user["id"], "user_updated", "user", user_id, f"Updated profile for {updated['email']}")
    return _enrich_user(db, updated)


@app.patch("/api/users/{user_id}/status")
def update_user_status(user_id: str, body: UserStatusIn, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    target = db.get_user(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if user_id == current_user["id"] and not body.is_active:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own admin account")
    if target["role"] == "admin" and target["is_active"] and not body.is_active and db.count_active_admins() <= 1:
        raise HTTPException(status_code=409, detail="Cannot deactivate the last active admin")

    updated = db.update_user(user_id, {"is_active": body.is_active})
    if not body.is_active:
        db.revoke_user_sessions(user_id)
    action = "user_activated" if body.is_active else "user_deactivated"
    auth.record_audit(db, current_user["id"], action, "user", user_id, f"Set active={body.is_active} for {updated['email']}")
    return _enrich_user(db, updated)


@app.patch("/api/users/{user_id}/role")
def update_user_role(user_id: str, body: UserRoleIn, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    target = db.get_user(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if user_id == current_user["id"] and body.role != "admin":
        raise HTTPException(status_code=400, detail="You cannot demote your own admin account")
    if target["role"] == "admin" and body.role != "admin" and target["is_active"] and db.count_active_admins() <= 1:
        raise HTTPException(status_code=409, detail="Cannot demote the last active admin")

    if body.managed_project_ids is not None:
        _validate_project_ids(db, body.managed_project_ids)

    old_role = target["role"]
    updated = db.update_user(user_id, {"role": body.role})
    if body.role == "manager":
        if body.managed_project_ids is not None:
            db.set_manager_projects(user_id, body.managed_project_ids)
    else:
        db.set_manager_projects(user_id, [])

    auth.record_audit(
        db,
        current_user["id"],
        "user_role_changed",
        "user",
        user_id,
        f"Changed role {old_role} -> {body.role} for {updated['email']}",
    )
    return _enrich_user(db, updated)


@app.get("/api/audit-logs")
def get_audit_logs(limit: int = Query(default=100, ge=1, le=500), current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    return db.get_audit_logs(limit=limit)


# ---- Protected State & Dashboard ----
@app.get("/api/state")
def state(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    allowed_projects = deps.get_authorized_project_ids(db, current_user)
    return {
        "employees": _authorized_employees_for_user(db, current_user),
        "projects": agent.project_overview(project_ids=allowed_projects),
        "tasks": _authorized_tasks_for_user(db, current_user),
    }


@app.post("/api/reset")
def reset(current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    agent.reset()
    auth.record_audit(db, current_user["id"], "workload_data_cleared", "system", "workbalance", "Cleared workload data")
    return {"ok": True}


@app.get("/api/dashboard")
def dashboard(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    allowed_projects = deps.get_authorized_project_ids(db, current_user)
    allowed_emps = {e["id"] for e in _authorized_employees_for_user(db, current_user)}
    result = agent.analyze(project_ids=allowed_projects, employee_ids=allowed_emps)
    if current_user["role"] == "employee":
        emp_id = deps.resolve_employee_id_for_user(db, current_user)
        result["tasks"] = [t for t in result["tasks"] if t.get("assignee") == emp_id]
    result["projects"] = agent.project_overview(project_ids=allowed_projects)
    return result


# ---- Projects ----
@app.get("/api/projects")
def projects(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    allowed = deps.get_authorized_project_ids(db, current_user)
    return agent.project_overview(project_ids=allowed)


@app.get("/api/projects/{pid}")
def get_project_detail(pid: str, current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    proj = db.get_project(pid)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    deps.ensure_project_access(db, current_user, pid)
    overview = agent.project_overview(project_ids={pid})[0]
    tasks = [t for t in _authorized_tasks_for_user(db, current_user) if t["project_id"] == pid]
    return {**overview, "tasks": tasks}


@app.post("/api/projects")
def add_project(p: ProjectIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    created = agent.add_project(p.model_dump())
    if current_user["role"] == "manager":
        db.assign_project_manager(created["id"], current_user["id"])
    auth.record_audit(db, current_user["id"], "project_created", "project", created["id"], created["name"])
    return created


@app.put("/api/projects/{pid}")
def edit_project(pid: str, p: ProjectIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    deps.ensure_project_access(db, current_user, pid)
    updated = agent.update_project(pid, p.model_dump())
    auth.record_audit(db, current_user["id"], "project_updated", "project", pid, updated["name"])
    return updated


@app.delete("/api/projects/{pid}")
def delete_project(pid: str, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    agent.delete_project(pid)
    auth.record_audit(db, current_user["id"], "project_deleted", "project", pid, "Deleted project")
    return {"ok": True}


# ---- Employees (Manager/Admin management; other reads remain scoped) ----
@app.get("/api/employees")
def list_employees(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    return _authorized_employees_for_user(db, current_user)


@app.get("/api/manager/employees")
def manager_employee_directory(current_user: dict = Depends(deps.require_manager)):
    return agent.employees


@app.get("/api/employees/{eid}")
def get_employee_detail(eid: str, current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    emp = agent.emp(eid)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    allowed_ids = {e["id"] for e in _authorized_employees_for_user(db, current_user)}
    if eid not in allowed_ids:
        raise HTTPException(status_code=403, detail="Not authorized to access this employee's profile")
    return emp


@app.get("/api/employee/me")
def get_own_employee_profile(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    emp_id = deps.resolve_employee_id_for_user(db, current_user)
    if not emp_id:
        return None
    return agent.emp(emp_id)


@app.put("/api/employee/profile")
def update_own_employee_profile(
    body: EmployeeProfileUpdateIn,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    emp_id = deps.resolve_employee_id_for_user(db, current_user)
    if not emp_id:
        raise HTTPException(status_code=404, detail="No employee work profile linked to this account")
    existing = agent.emp(emp_id)
    fields = {
        "name": existing["name"],
        "email": existing.get("email", ""),
        "role": existing.get("role", ""),
        "department": existing.get("department", ""),
        "experience": existing.get("experience", ""),
        "skills": [x.strip() for x in body.skills if x.strip()] if body.skills is not None else existing["skills"],
        "capacity": existing["capacity"],
        "other_hours": body.other_hours if body.other_hours is not None else existing["other_hours"],
    }
    return agent.update_employee(emp_id, fields)


@app.post("/api/employees")
def add_employee(e: EmployeeIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    payload = e.model_dump()
    email = payload.get("email", "").strip().lower()
    if not _is_valid_email(email):
        raise HTTPException(status_code=422, detail="Enter a valid employee email address for login.")
    if db.get_employee_by_email(email):
        raise HTTPException(status_code=409, detail="An employee profile already uses this email.")

    existing_user = db.get_user_by_email(email)
    if existing_user:
        if existing_user["role"] != "employee":
            raise HTTPException(status_code=409, detail="This email belongs to a non-employee login account.")
        if existing_user.get("employee_id") and db.get_employee(existing_user["employee_id"]):
            raise HTTPException(status_code=409, detail="This employee login is already linked to a workload profile.")

    requested_auto_assign = payload.pop("auto_assign", True)
    payload["email"] = email
    result = agent.register_employee(payload, auto_assign=False)
    employee = result["employee"]
    login_account_reactivated = bool(existing_user and not existing_user["is_active"])
    temporary_password = (
        auth.generate_temporary_password()
        if not existing_user or login_account_reactivated
        else None
    )
    try:
        if existing_user:
            user_fields = {
                "full_name": employee["name"],
                "email": email,
                "department": employee["department"],
                "job_title": employee["role"],
                "employee_id": employee["id"],
            }
            if temporary_password:
                user_fields.update(
                    {
                        "password_hash": auth.hash_password(temporary_password),
                        "is_active": True,
                        "must_change_password": True,
                    }
                )
            updated_user = db.update_user(
                existing_user["id"],
                user_fields,
            )
            if not updated_user:
                raise RuntimeError("The existing employee login could not be updated.")
        else:
            now = _now_iso()
            db.insert_user(
                {
                    "id": db.next_id("u"),
                    "full_name": employee["name"],
                    "email": email,
                    "password_hash": auth.hash_password(temporary_password),
                    "role": "employee",
                    "department": employee["department"],
                    "job_title": employee["role"],
                    "employee_code": None,
                    "employee_id": employee["id"],
                    "is_active": True,
                    "must_change_password": True,
                    "created_at": now,
                    "updated_at": now,
                    "last_login_at": None,
                }
            )
    except Exception as exc:
        db.delete_employee(employee["id"])
        agent.touch()
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(status_code=409, detail="A login account already uses this email.")
        raise

    email_result = (
        email_service.send_employee_credentials_email(employee, email, temporary_password)
        if temporary_password
        else None
    )
    auto_assignment = None
    if current_user["role"] == "admin" and requested_auto_assign:
        auto_assignment = agent.auto_assign_for_employee(employee["id"], source="onboarding")

    if login_account_reactivated:
        audit_details = f"Created employee profile and reactivated existing login for {email}"
    elif existing_user:
        audit_details = f"Created employee profile and linked existing login for {email}"
    else:
        audit_details = f"Created employee profile and login for {email}"

    auth.record_audit(
        db,
        current_user["id"],
        "employee_registered",
        "employee",
        employee["id"],
        audit_details,
    )
    return {
        **employee,
        "auto_assignment": auto_assignment,
        "login_account_reactivated": login_account_reactivated,
        "login_account_linked": bool(existing_user),
        "login_credentials": {
            "email": email,
            "temporary_password": temporary_password,
            "must_change_password": True,
        } if temporary_password else None,
        "credential_email": {
            "status": email_result["status"],
            "provider": email_result["provider"],
            "error": email_result["error"],
        } if email_result else None,
    }


@app.put("/api/employees/{eid}")
def edit_employee(eid: str, e: EmployeeIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    payload = e.model_dump()
    payload.pop("auto_assign", None)
    existing = agent.emp(eid)
    if not existing:
        raise HTTPException(status_code=404, detail="Employee not found")

    linked_users = [
        user for user in db.get_users(role="employee")
        if user.get("employee_id") == eid
    ]
    email = payload.get("email", "").strip().lower()
    if current_user["role"] == "manager" or linked_users:
        if not _is_valid_email(email):
            raise HTTPException(status_code=422, detail="Enter a valid employee email address.")
        matching_employee = db.get_employee_by_email(email)
        if matching_employee and matching_employee["id"] != eid:
            raise HTTPException(status_code=409, detail="Another employee profile already uses this email.")
        matching_user = db.get_user_by_email(email)
        if matching_user and matching_user["id"] not in {user["id"] for user in linked_users}:
            raise HTTPException(status_code=409, detail="Another login account already uses this email.")
        payload["email"] = email

    updated = agent.update_employee(eid, payload)
    for user in linked_users:
        db.update_user(
            user["id"],
            {
                "full_name": updated["name"],
                "email": updated["email"],
                "department": updated["department"],
                "job_title": updated["role"],
                "employee_id": eid,
            },
        )
    auth.record_audit(db, current_user["id"], "employee_updated", "employee", eid, updated["name"])
    return updated


@app.delete("/api/employees/{eid}")
def delete_employee(eid: str, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    linked_users = [
        user for user in db.get_users(role="employee")
        if user.get("employee_id") == eid
    ]
    agent.delete_employee(eid)
    for user in linked_users:
        db.update_user(user["id"], {"is_active": False})
        db.revoke_user_sessions(user["id"])
    auth.record_audit(
        db,
        current_user["id"],
        "employee_deleted",
        "employee",
        eid,
        "Deleted employee profile and deactivated linked employee accounts",
    )
    return {"ok": True}


# ---- Tasks ----
@app.get("/api/tasks")
def list_tasks(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    return _authorized_tasks_for_user(db, current_user)


@app.get("/api/tasks/{tid}")
def get_task_detail(tid: str, current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    task = agent.task(tid)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if current_user["role"] == "manager":
        deps.ensure_project_access(db, current_user, task["project_id"])
    elif current_user["role"] == "employee":
        emp_id = deps.resolve_employee_id_for_user(db, current_user)
        if task.get("assignee") != emp_id:
            raise HTTPException(status_code=403, detail="Not authorized to view another employee's task")
    return task


@app.post("/api/tasks")
def add_task(t: TaskIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    deps.ensure_project_access(db, current_user, t.project_id)
    payload = t.model_dump()
    auto_assign = payload.pop("auto_assign", False)
    created = agent.add_task(payload, auto_assign=auto_assign)
    auth.record_audit(db, current_user["id"], "task_created", "task", created["id"], f"{created['name']} (project={created['project_id']})")
    return created


@app.put("/api/tasks/{tid}")
def edit_task(tid: str, t: TaskIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    existing = agent.task(tid)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    deps.ensure_project_access(db, current_user, existing["project_id"])
    deps.ensure_project_access(db, current_user, t.project_id)
    payload = t.model_dump()
    payload.pop("auto_assign", None)
    return agent.update_task(tid, payload)


@app.delete("/api/tasks/{tid}")
def delete_task(tid: str, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    existing = agent.task(tid)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    deps.ensure_project_access(db, current_user, existing["project_id"])
    agent.delete_task(tid)
    return {"ok": True}


@app.patch("/api/tasks/{tid}/progress")
def update_task_progress(
    tid: str,
    body: TaskProgressIn,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    existing = agent.task(tid)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    if current_user["role"] == "manager":
        deps.ensure_project_access(db, current_user, existing["project_id"])
    elif current_user["role"] == "employee":
        emp_id = deps.resolve_employee_id_for_user(db, current_user)
        if existing.get("assignee") != emp_id:
            raise HTTPException(status_code=403, detail="You can only update progress on your own tasks")
    return agent.update_task_progress(tid, body.progress, body.status, body.notes)


@app.post("/api/tasks/{tid}/complete")
def complete_task(
    tid: str,
    c: CompleteIn,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    existing = agent.task(tid)
    if not existing:
        raise HTTPException(status_code=404, detail="Task not found")
    if current_user["role"] == "manager":
        deps.ensure_project_access(db, current_user, existing["project_id"])
    elif current_user["role"] == "employee":
        emp_id = deps.resolve_employee_id_for_user(db, current_user)
        if existing.get("assignee") != emp_id:
            raise HTTPException(status_code=403, detail="You can only complete tasks assigned to you")
    return agent.complete(tid, c.actual_days, c.actual_hours)


# ---- AI Agent (Admin & Authorized Manager) ----
def _ensure_proposal_scope(db, user: dict, proposal: Optional[dict], overrides: Dict[str, str] = None):
    if user["role"] == "admin":
        return
    allowed = deps.get_authorized_project_ids(db, user) or set()
    if proposal:
        scope = proposal.get("scope_project_ids")
        if scope is None:
            # Proposal was generated across all projects; verify every task in proposal belongs to manager
            for t in proposal.get("analysis", {}).get("tasks", []):
                if t.get("project_id") not in allowed:
                    raise HTTPException(status_code=403, detail="Proposal includes projects outside your authorization")
        elif any(pid not in allowed for pid in scope):
            raise HTTPException(status_code=403, detail="Proposal includes projects outside your authorization")
    for tid in (overrides or {}):
        tk = agent.task(tid)
        if tk and tk["project_id"] not in allowed:
            raise HTTPException(status_code=403, detail="Cannot override tasks in unauthorized projects")


@app.post("/api/agent/auto-assign/{eid}")
def auto_assign_employee_route(eid: str, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    res = agent.auto_assign_for_employee(eid, source="manual")
    auth.record_audit(db, current_user["id"], "agent_auto_assign", "employee", eid, res.get("message", ""))
    return res


@app.post("/api/agent/run")
def run_agent(current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    allowed_projects = deps.get_authorized_project_ids(db, current_user)
    if current_user["role"] == "manager" and not allowed_projects:
        raise HTTPException(status_code=403, detail="No authorized projects assigned to run analysis on")
    allowed_emps = {e["id"] for e in _authorized_employees_for_user(db, current_user)}
    return agent.run(project_ids=allowed_projects, employee_ids=allowed_emps)


@app.get("/api/agent/proposal")
def get_proposal(current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    prop = agent.proposal
    if prop and current_user["role"] == "manager":
        allowed = deps.get_authorized_project_ids(db, current_user) or set()
        scope = prop.get("scope_project_ids")
        if scope is None or any(pid not in allowed for pid in scope):
            return None
    return prop


@app.get("/api/agent/history")
def get_history(current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    hist = agent.history[::-1]
    if current_user["role"] == "admin":
        return hist
    allowed = deps.get_authorized_project_ids(db, current_user) or set()
    return [h for h in hist if all(m.get("project_id") in allowed for m in h.get("moves", []))]


@app.post("/api/agent/preview")
def preview(d: DecisionIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    _ensure_proposal_scope(db, current_user, agent.proposal, d.overrides)
    return agent.preview(d.strategy, d.overrides)


@app.post("/api/agent/approve")
def approve(d: DecisionIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    _ensure_proposal_scope(db, current_user, agent.proposal)
    rec = agent.decide("approve", d.strategy, None, d.note)
    auth.record_audit(db, current_user["id"], "agent_proposal_approved", "proposal", rec["proposal_id"] or "", d.note or rec["strategy"] or "")
    return rec


@app.post("/api/agent/modify")
def modify(d: DecisionIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    _ensure_proposal_scope(db, current_user, agent.proposal, d.overrides)
    if current_user["role"] == "manager" and not d.note.strip():
        raise HTTPException(status_code=422, detail="Managers must provide a recorded reason when modifying proposed assignments")
    rec = agent.decide("modify", d.strategy, d.overrides, d.note)
    auth.record_audit(db, current_user["id"], "agent_proposal_modified", "proposal", rec["proposal_id"] or "", d.note)
    return rec


@app.post("/api/agent/reject")
def reject(d: DecisionIn, current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    _ensure_proposal_scope(db, current_user, agent.proposal)
    rec = agent.decide("reject", None, None, d.note)
    auth.record_audit(db, current_user["id"], "agent_proposal_rejected", "proposal", rec["proposal_id"] or "", d.note)
    return rec


# ---- Feedback & Reports ----
@app.get("/api/feedback")
def feedback(current_user: dict = Depends(deps.require_manager), db=Depends(deps.get_db)):
    fb = agent.feedback()
    if current_user["role"] == "admin":
        return fb
    allowed = deps.get_authorized_project_ids(db, current_user) or set()
    allowed_task_names = {t["name"] for t in agent.tasks if t["project_id"] in allowed}
    fb["history"] = [h for h in fb["history"] if all(m.get("project_id") in allowed for m in h.get("moves", []))]
    fb["outcomes"] = [o for o in fb["outcomes"] if o["task"] in allowed_task_names]
    return fb


@app.post("/api/employee-feedback", status_code=status.HTTP_201_CREATED)
def submit_employee_feedback(
    body: EmployeeFeedbackIn,
    current_user: dict = Depends(deps.get_current_user),
    db=Depends(deps.get_db),
):
    emp_id = deps.resolve_employee_id_for_user(db, current_user)
    item = db.insert_employee_feedback(
        {
            "id": db.next_id("fb"),
            "user_id": current_user["id"],
            "employee_id": emp_id,
            "category": body.category,
            "subject": body.subject,
            "message": body.message,
            "is_confidential": 1,
            "status": "open",
            "created_at": _now_iso(),
        }
    )
    return item


@app.get("/api/employee-feedback")
def list_employee_feedback(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    # Managers must not access confidential employee feedback
    if current_user["role"] == "manager":
        raise HTTPException(status_code=403, detail="Managers cannot access confidential employee feedback")
    if current_user["role"] == "admin":
        return db.get_employee_feedback()
    return db.get_employee_feedback(user_id=current_user["id"])


# ---- Emails & Settings ----
@app.get("/api/emails")
def emails(current_user: dict = Depends(deps.get_current_user), db=Depends(deps.get_db)):
    all_emails = agent.emails
    if current_user["role"] == "admin":
        scoped = all_emails
    elif current_user["role"] == "manager":
        allowed = deps.get_authorized_project_ids(db, current_user) or set()
        task_proj = {t["id"]: t["project_id"] for t in agent.tasks}
        scoped = [em for em in all_emails if task_proj.get(em["task_id"]) in allowed]
    else:
        emp_id = deps.resolve_employee_id_for_user(db, current_user)
        user_email = current_user["email"].lower()
        scoped = [
            em for em in all_emails
            if em["employee_id"] == emp_id or (em.get("recipient_email") or "").lower() == user_email
        ]
    return {
        "smtp_configured": email_service.configured(),
        "smtp": email_service.get_smtp_info() if current_user["role"] == "admin" else None,
        "emails": scoped,
    }


@app.post("/api/emails/resend-pending")
def resend_pending_emails(current_user: dict = Depends(deps.require_admin)):
    return agent.resend_pending_emails()


@app.post("/api/emails/{mid}/resend")
def resend_email(mid: str, current_user: dict = Depends(deps.require_admin)):
    return agent.resend_email(mid)


@app.post("/api/settings/smtp")
def save_smtp(s: SmtpSettingsIn, current_user: dict = Depends(deps.require_admin), db=Depends(deps.get_db)):
    info = email_service.save_smtp_settings(
        host=s.host,
        port=s.port,
        user=s.user,
        password=s.password,
        from_email=s.from_email,
        use_tls=s.use_tls,
    )
    auth.record_audit(db, current_user["id"], "smtp_settings_updated", "system", "smtp", f"Updated SMTP host={s.host}")
    return {"ok": True, "smtp": info}
