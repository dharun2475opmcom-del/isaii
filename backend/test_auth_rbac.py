"""Comprehensive Authentication & RBAC test suite for WorkBalance Phase 1."""
from datetime import datetime, timedelta, timezone
import os
import tempfile
import uuid

os.environ["GEMINI_API_KEY"] = ""
os.environ["WORKBALANCE_DISABLE_DOTENV"] = "1"
os.environ["JWT_SECRET_KEY"] = "test-suite-jwt-secret-key-0123456789abcdef"

from fastapi.testclient import TestClient
import pytest

import agent as agent_mod
from agent import WorkBalanceAgent
import auth
from create_admin import create_admin_account
from test_fixtures import seed_sample_workload
import main


@pytest.fixture()
def env():
    with tempfile.TemporaryDirectory() as tmp:
        database_name = f"auth_test_{uuid.uuid4().hex}"
        main.agent.close()
        new_agent = WorkBalanceAgent(database_name=database_name)
        main.agent = new_agent
        agent_mod.agent = new_agent
        seed_sample_workload(new_agent)
        auth.login_rate_limiter.reset()

        admin_user = create_admin_account(
            full_name="Root Admin",
            email="admin@workbalance.io",
            password="AdminPassword@1",
            database_name=database_name,
        )

        # Create a second project that Manager M1 is NOT authorized on
        proj1 = main.agent.projects[0]
        proj2 = main.agent.add_project(
            {
                "name": "Secret R&D",
                "client": "Internal",
                "description": "Restricted project",
                "status": "active",
            }
        )
        # Task on proj2 assigned to Arun (e1)
        task_proj2 = main.agent.add_task(
            {
                "name": "R&D Prototype",
                "skill": "Python",
                "project_id": proj2["id"],
                "hours": 4,
                "assignee": "e1",
                "deadline_days": 4,
                "priority": "High",
            }
        )

        try:
            with TestClient(main.app) as client:
                # Login as admin and provision manager + two employees
                r_login = client.post("/api/auth/login", json={"email": "admin@workbalance.io", "password": "AdminPassword@1"})
                assert r_login.status_code == 200
                admin_token = r_login.json()["access_token"]
                admin_hdr = {"Authorization": f"Bearer {admin_token}"}

                r_mgr = client.post(
                    "/api/users",
                    headers=admin_hdr,
                    json={
                        "full_name": "Maya Manager",
                        "email": "maya@workbalance.io",
                        "password": "ManagerPassword@1",
                        "role": "manager",
                        "department": "Engineering",
                        "job_title": "Engineering Manager",
                        "managed_project_ids": [proj1["id"]],
                    },
                )
                assert r_mgr.status_code == 201
                mgr_user = r_mgr.json()

                # Employee 1 linked to Arun (e1)
                r_emp1 = client.post(
                    "/api/users",
                    headers=admin_hdr,
                    json={
                        "full_name": "Arun",
                        "email": "arun@workbalance.io",
                        "password": "EmployeePassword@1",
                        "role": "employee",
                        "department": "Engineering",
                        "job_title": "Backend Engineer",
                        "employee_id": "e1",
                    },
                )
                assert r_emp1.status_code == 201
                emp1_user = r_emp1.json()

                # Employee 2 linked to Bala (e2)
                r_emp2 = client.post(
                    "/api/users",
                    headers=admin_hdr,
                    json={
                        "full_name": "Bala",
                        "email": "bala@workbalance.io",
                        "password": "EmployeePassword@1",
                        "role": "employee",
                        "department": "Engineering",
                        "job_title": "Frontend Developer",
                        "employee_id": "e2",
                    },
                )
                assert r_emp2.status_code == 201
                emp2_user = r_emp2.json()

                yield {
                    "client": client,
                    "database_name": database_name,
                    "admin_user": admin_user,
                    "mgr_user": mgr_user,
                    "emp1_user": emp1_user,
                    "emp2_user": emp2_user,
                    "proj1": proj1,
                    "proj2": proj2,
                    "task_proj2": task_proj2,
                }
        finally:
            new_agent.close()


def _login_headers(client: TestClient, email: str, password: str):
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    data = res.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data, res


def test_successful_login_and_me_no_sensitive_leak(env):
    client = env["client"]
    hdr, data, res = _login_headers(client, "admin@workbalance.io", "AdminPassword@1")
    assert data["token_type"] == "bearer"
    assert "password_hash" not in data["user"]
    assert "refresh_token" not in data
    assert auth.REFRESH_COOKIE_NAME in res.cookies
    assert auth.CSRF_COOKIE_NAME in res.cookies

    me = client.get("/api/auth/me", headers=hdr)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@workbalance.io"
    assert me.json()["role"] == "admin"
    assert "password_hash" not in me.json()

    # Portal mismatch must be rejected with 403; matching portal succeeds
    mismatch = client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "EmployeePassword@1", "portal": "manager"})
    assert mismatch.status_code == 403
    match_emp = client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "EmployeePassword@1", "portal": "employee"})
    assert match_emp.status_code == 200
    match_mgr = client.post("/api/auth/login", json={"email": "maya@workbalance.io", "password": "ManagerPassword@1", "portal": "manager"})
    assert match_mgr.status_code == 200
    admin_via_manager_portal = client.post(
        "/api/auth/login",
        json={"email": "admin@workbalance.io", "password": "AdminPassword@1", "portal": "manager"},
    )
    assert admin_via_manager_portal.status_code == 200
    assert admin_via_manager_portal.json()["user"]["role"] == "admin"


def test_invalid_login_and_rate_limiting(env):
    client = env["client"]
    bad = client.post("/api/auth/login", json={"email": "admin@workbalance.io", "password": "WrongPassword@1"})
    assert bad.status_code == 401

    bad_user = client.post("/api/auth/login", json={"email": "nobody@workbalance.io", "password": "WrongPassword@1"})
    assert bad_user.status_code == 401

    # Trigger rate limit after 5 failed attempts on same email
    for _ in range(4):
        client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "WrongPassword@1"})
    fifth = client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "WrongPassword@1"})
    assert fifth.status_code == 401
    sixth = client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "EmployeePassword@1"})
    assert sixth.status_code == 429


def test_refresh_rotation_csrf_and_logout(env):
    client = env["client"]
    _, _, login_res = _login_headers(client, "arun@workbalance.io", "EmployeePassword@1")
    old_refresh = login_res.cookies[auth.REFRESH_COOKIE_NAME]
    csrf = login_res.cookies[auth.CSRF_COOKIE_NAME]

    # Missing CSRF header with cookie must be rejected
    no_csrf = client.post("/api/auth/refresh")
    assert no_csrf.status_code == 403

    # Valid refresh rotates token
    ref = client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]
    new_csrf = ref.cookies[auth.CSRF_COOKIE_NAME]
    assert ref.cookies[auth.REFRESH_COOKIE_NAME] != old_refresh

    # Old rotated refresh token must be rejected
    client.cookies.set(auth.REFRESH_COOKIE_NAME, old_refresh)
    client.cookies.set(auth.CSRF_COOKIE_NAME, csrf)
    reused = client.post("/api/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert reused.status_code == 401

    # Logout revokes session
    client.cookies.set(auth.REFRESH_COOKIE_NAME, ref.cookies[auth.REFRESH_COOKIE_NAME])
    client.cookies.set(auth.CSRF_COOKIE_NAME, new_csrf)
    out = client.post("/api/auth/logout", headers={"X-CSRF-Token": new_csrf})
    assert out.status_code == 200

    # Refresh after logout must fail
    after_out = client.post("/api/auth/refresh", headers={"X-CSRF-Token": new_csrf})
    assert after_out.status_code == 401

    # Access token still works only if valid, wait: /api/auth/me validates JWT; expired token fails
    expired = auth.create_access_token(env["emp1_user"]["id"], "employee", expires_delta=timedelta(seconds=-5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 200


def test_expired_session_rejected(env):
    client = env["client"]
    client.cookies.clear()
    db = main.agent.db
    raw = auth.generate_refresh_token()
    db.insert_session(
        {
            "id": db.next_id("s"),
            "user_id": env["emp1_user"]["id"],
            "refresh_token_hash": auth.hash_refresh_token(raw),
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
            "revoked_at": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    res = client.post("/api/auth/refresh", json={"refresh_token": raw})
    assert res.status_code == 401


def test_protected_routes_require_auth(env):
    client = env["client"]
    for method, path in [
        ("GET", "/api/auth/me"),
        ("GET", "/api/dashboard"),
        ("GET", "/api/projects"),
        ("GET", "/api/employees"),
        ("GET", "/api/tasks"),
        ("GET", "/api/users"),
        ("GET", "/api/audit-logs"),
    ]:
        r = client.request(method, path)
        assert r.status_code == 401, (path, r.status_code)


def test_admin_permissions_and_role_changes(env):
    client = env["client"]
    hdr, _, _ = _login_headers(client, "admin@workbalance.io", "AdminPassword@1")

    assert client.get("/api/users", headers=hdr).status_code == 200
    assert client.get("/api/audit-logs", headers=hdr).status_code == 200
    assert client.get("/api/projects", headers=hdr).status_code == 200
    assert len(client.get("/api/projects", headers=hdr).json()) == 2

    # Edit user and change role
    emp2_id = env["emp2_user"]["id"]
    upd = client.put(
        f"/api/users/{emp2_id}",
        headers=hdr,
        json={
            "full_name": "Bala Updated",
            "email": "bala@workbalance.io",
            "department": "Engineering",
            "job_title": "Lead Frontend",
            "employee_code": "EMP-002",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["job_title"] == "Lead Frontend"

    role_chg = client.patch(
        f"/api/users/{emp2_id}/role",
        headers=hdr,
        json={"role": "manager", "managed_project_ids": [env["proj2"]["id"]]},
    )
    assert role_chg.status_code == 200
    assert role_chg.json()["role"] == "manager"
    assert role_chg.json()["managed_project_ids"] == [env["proj2"]["id"]]


def test_employee_user_creation_always_creates_linked_profile(env):
    client = env["client"]
    admin_hdr, _, _ = _login_headers(client, "admin@workbalance.io", "AdminPassword@1")

    created = client.post(
        "/api/users",
        headers=admin_hdr,
        json={
            "full_name": "Profile Linked Employee",
            "email": "profile.linked@workbalance.io",
            "password": "InitialEmployee@1",
            "role": "employee",
            "department": "Engineering",
            "job_title": "Software Engineer",
            "create_employee_profile": False,
            "skills": ["Python", "React"],
            "capacity": 40,
        },
    )
    assert created.status_code == 201, created.text
    user = created.json()
    assert user["employee_id"]
    profile = main.agent.db.get_employee(user["employee_id"])
    assert profile["email"] == user["email"]
    assert profile["name"] == user["full_name"]
    assert profile["skills"] == ["Python", "React"]


def test_manager_permissions_and_unauthorized_project_block(env):
    client = env["client"]
    hdr, _, _ = _login_headers(client, "maya@workbalance.io", "ManagerPassword@1")

    # Manager cannot access admin-only routes or confidential employee feedback
    assert client.get("/api/users", headers=hdr).status_code == 403
    assert client.get("/api/audit-logs", headers=hdr).status_code == 403
    assert client.post("/api/reset", headers=hdr).status_code == 403
    assert client.get("/api/employee-feedback", headers=hdr).status_code == 403

    # A manager can create a project and is automatically assigned access to it.
    created = client.post("/api/projects", headers=hdr, json={"name": "Manager Project"})
    assert created.status_code == 200, created.text
    created_project = created.json()
    assert created_project["id"] in main.agent.db.get_manager_project_ids(env["mgr_user"]["id"])

    # Manager sees only authorized projects (proj1 and their new project), NOT proj2
    projs = client.get("/api/projects", headers=hdr).json()
    assert {p["id"] for p in projs} == {env["proj1"]["id"], created_project["id"]}
    assert client.get(f"/api/projects/{created_project['id']}", headers=hdr).status_code == 200
    assert client.get(f"/api/projects/{env['proj2']['id']}", headers=hdr).status_code == 403
    assert client.put(f"/api/projects/{env['proj2']['id']}", headers=hdr, json={"name": "Hacked", "status": "active"}).status_code == 403

    # Manager cannot create or read tasks in unauthorized project
    assert client.get(f"/api/tasks/{env['task_proj2']['id']}", headers=hdr).status_code == 403
    assert (
        client.post(
            "/api/tasks",
            headers=hdr,
            json={"name": "Unauthorized Task", "skill": "Python", "project_id": env["proj2"]["id"], "hours": 4, "deadline_days": 2},
        ).status_code
        == 403
    )

    # Manager CAN run AI agent on authorized project & modify with recorded reason
    run_res = client.post("/api/agent/run", headers=hdr)
    assert run_res.status_code == 200
    mod_no_reason = client.post("/api/agent/modify", headers=hdr, json={"strategy": "balanced", "overrides": {}, "note": ""})
    assert mod_no_reason.status_code == 422
    mod_ok = client.post("/api/agent/modify", headers=hdr, json={"strategy": "balanced", "overrides": {}, "note": "Approved sprint shift"})
    assert mod_ok.status_code == 200


def test_manager_employee_provisioning_and_first_login_password_flow(env):
    client = env["client"]
    manager_hdr, _, _ = _login_headers(client, "maya@workbalance.io", "ManagerPassword@1")

    directory = client.get("/api/manager/employees", headers=manager_hdr)
    assert directory.status_code == 200
    assert {employee["id"] for employee in directory.json()} == {"e1", "e2", "e3", "e4"}

    payload = {
        "name": "New Employee",
        "email": "new.employee@workbalance.io",
        "role": "Data Analyst",
        "department": "Analytics",
        "experience": "Mid",
        "skills": ["Python", "SQL"],
        "capacity": 40,
        "other_hours": 2,
        "auto_assign": True,
    }
    created = client.post("/api/employees", headers=manager_hdr, json=payload)
    assert created.status_code == 200, created.text
    created_data = created.json()
    credentials = created_data["login_credentials"]
    assert created_data["auto_assignment"] is None
    assert credentials["email"] == payload["email"]
    assert credentials["must_change_password"] is True
    assert auth.check_password_strength(credentials["temporary_password"])[0]
    assert client.post("/api/employees", headers=manager_hdr, json={**payload, "name": "Duplicate"}).status_code == 409

    db = main.agent.db
    account = db.get_user_by_email(payload["email"], include_hash=True)
    assert account["employee_id"] == created_data["id"]
    assert account["role"] == "employee"
    assert account["must_change_password"] is True
    assert auth.verify_password(credentials["temporary_password"], account["password_hash"])
    audit_details = [
        row["details"]
        for row in db.get_audit_logs(limit=500)
        if row["target_id"] == created_data["id"]
    ]
    assert all(credentials["temporary_password"] not in details for details in audit_details)

    employee_login = client.post(
        "/api/auth/login",
        json={"email": payload["email"], "password": credentials["temporary_password"], "portal": "employee"},
    )
    assert employee_login.status_code == 200
    assert employee_login.json()["user"]["must_change_password"] is True
    employee_hdr = {"Authorization": f"Bearer {employee_login.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=employee_hdr).status_code == 200
    assert client.get("/api/tasks", headers=employee_hdr).status_code == 403
    assert client.delete("/api/employees/e1", headers=manager_hdr).status_code == 409

    same_password = client.post(
        "/api/auth/first-login-password",
        headers=employee_hdr,
        json={"new_password": credentials["temporary_password"]},
    )
    assert same_password.status_code == 422
    changed = client.post(
        "/api/auth/first-login-password",
        headers=employee_hdr,
        json={"new_password": "NewEmployee@Password2"},
    )
    assert changed.status_code == 200
    assert db.get_user(account["id"])["must_change_password"] is False
    assert client.post(
        "/api/auth/refresh",
        json={"refresh_token": employee_login.cookies[auth.REFRESH_COOKIE_NAME]},
        headers={"X-CSRF-Token": employee_login.cookies[auth.CSRF_COOKIE_NAME]},
    ).status_code == 401
    employee_relogin = client.post(
        "/api/auth/login",
        json={"email": payload["email"], "password": "NewEmployee@Password2"},
    )
    assert employee_relogin.status_code == 200

    updated_payload = {
        **payload,
        "name": "Updated Employee",
        "email": "updated.employee@workbalance.io",
        "department": "Data",
        "role": "Senior Analyst",
        "auto_assign": False,
    }
    updated = client.put(
        f"/api/employees/{created_data['id']}",
        headers=manager_hdr,
        json=updated_payload,
    )
    assert updated.status_code == 200, updated.text
    synced_account = db.get_user(account["id"])
    assert synced_account["full_name"] == "Updated Employee"
    assert synced_account["email"] == "updated.employee@workbalance.io"
    assert synced_account["department"] == "Data"
    assert synced_account["job_title"] == "Senior Analyst"

    removed = client.delete(f"/api/employees/{created_data['id']}", headers=manager_hdr)
    assert removed.status_code == 200
    assert db.get_employee(created_data["id"]) is None
    deactivated_account = db.get_user(account["id"])
    assert deactivated_account["is_active"] is False
    assert deactivated_account["employee_id"] is None
    revoked_refresh = client.post(
        "/api/auth/refresh",
        json={"refresh_token": employee_relogin.cookies[auth.REFRESH_COOKIE_NAME]},
        headers={"X-CSRF-Token": employee_relogin.cookies[auth.CSRF_COOKIE_NAME]},
    )
    assert revoked_refresh.status_code == 401
    assert client.post(
        "/api/auth/login",
        json={"email": "updated.employee@workbalance.io", "password": "NewEmployee@Password2"},
    ).status_code == 403


def test_manager_links_existing_unlinked_employee_login(env):
    client = env["client"]
    manager_hdr, _, _ = _login_headers(client, "maya@workbalance.io", "ManagerPassword@1")
    db = main.agent.db
    email = "existing.unlinked@workbalance.io"
    password_hash = auth.hash_password("ExistingLogin@Password1")
    existing_user = db.insert_user(
        {
            "id": db.next_id("u"),
            "full_name": "Existing Login",
            "email": email,
            "password_hash": password_hash,
            "role": "employee",
            "department": "Original Department",
            "job_title": "Original Title",
            "employee_id": None,
            "is_active": True,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "last_login_at": None,
        }
    )

    created = client.post(
        "/api/employees",
        headers=manager_hdr,
        json={
            "name": "Existing Login",
            "email": email,
            "role": "AI Engineer",
            "department": "AI",
            "experience": "Mid",
            "skills": ["Full stack"],
            "capacity": 40,
            "other_hours": 0,
            "auto_assign": False,
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()
    assert data["login_account_linked"] is True
    assert data["login_credentials"] is None
    assert data["credential_email"] is None
    assert data["email"] == email
    assert data["name"] == "Existing Login"

    linked_user = db.get_user(existing_user["id"], include_hash=True)
    assert linked_user["employee_id"] == data["id"]
    assert linked_user["password_hash"] == password_hash
    assert linked_user["department"] == "AI"
    assert linked_user["job_title"] == "AI Engineer"
    assert auth.verify_password("ExistingLogin@Password1", linked_user["password_hash"])

    employee_login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "ExistingLogin@Password1", "portal": "employee"},
    )
    assert employee_login.status_code == 200
    employee_hdr = {"Authorization": f"Bearer {employee_login.json()['access_token']}"}
    profile = client.get("/api/employee/me", headers=employee_hdr)
    assert profile.status_code == 200
    assert profile.json()["id"] == data["id"]


def test_manager_reactivates_deactivated_employee_login(env):
    client = env["client"]
    manager_hdr, _, _ = _login_headers(client, "maya@workbalance.io", "ManagerPassword@1")
    db = main.agent.db
    email = "deactivated.employee@workbalance.io"
    old_password_hash = auth.hash_password("OldEmployee@Password1")
    existing_user = db.insert_user(
        {
            "id": db.next_id("u"),
            "full_name": "Returning Employee",
            "email": email,
            "password_hash": old_password_hash,
            "role": "employee",
            "employee_id": None,
            "is_active": False,
            "must_change_password": False,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
            "last_login_at": None,
        }
    )

    created = client.post(
        "/api/employees",
        headers=manager_hdr,
        json={
            "name": "Returning Employee",
            "email": email,
            "role": "Engineer",
            "department": "Engineering",
            "experience": "Senior",
            "skills": ["Python"],
            "capacity": 40,
            "other_hours": 0,
            "auto_assign": False,
        },
    )
    assert created.status_code == 200, created.text
    data = created.json()
    credentials = data["login_credentials"]
    assert data["login_account_linked"] is True
    assert data["login_account_reactivated"] is True
    assert credentials["must_change_password"] is True
    assert auth.check_password_strength(credentials["temporary_password"])[0]

    linked_user = db.get_user(existing_user["id"], include_hash=True)
    assert linked_user["is_active"] is True
    assert linked_user["must_change_password"] is True
    assert linked_user["employee_id"] == data["id"]
    assert linked_user["password_hash"] != old_password_hash
    assert not auth.verify_password("OldEmployee@Password1", linked_user["password_hash"])

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": credentials["temporary_password"], "portal": "employee"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["must_change_password"] is True


def test_employee_permissions_and_isolation(env):
    client = env["client"]
    hdr, _, _ = _login_headers(client, "arun@workbalance.io", "EmployeePassword@1")
    assert client.get("/api/manager/employees", headers=hdr).status_code == 403

    # Employee sees only own employee record and own tasks
    emps = client.get("/api/employees", headers=hdr).json()
    assert [e["id"] for e in emps] == ["e1"]
    assert client.get("/api/employees/e2", headers=hdr).status_code == 403

    tasks = client.get("/api/tasks", headers=hdr).json()
    assert all(t["assignee"] == "e1" for t in tasks)
    assert client.get("/api/tasks/t2", headers=hdr).status_code == 403  # Bala's task

    # Employee cannot update another employee's task progress or complete it
    assert client.patch("/api/tasks/t2/progress", headers=hdr, json={"progress": 50}).status_code == 403
    assert client.post("/api/tasks/t2/complete", headers=hdr, json={"actual_days": 2, "actual_hours": 5}).status_code == 403

    # Employee CAN update own task progress and submit confidential feedback
    prog = client.patch("/api/tasks/t1/progress", headers=hdr, json={"progress": 60, "status": "in_progress"})
    assert prog.status_code == 200
    assert prog.json()["progress"] == 60
    assert prog.json()["status"] == "in_progress"

    fb_post = client.post("/api/employee-feedback", headers=hdr, json={"category": "workload", "subject": "Heavy week", "message": "Need help with Python tasks"})
    assert fb_post.status_code == 201
    assert len(client.get("/api/employee-feedback", headers=hdr).json()) == 1

    # Employee forbidden from management/admin endpoints and unauthorized role change
    assert client.get("/api/users", headers=hdr).status_code == 403
    assert client.patch(f"/api/users/{env['emp1_user']['id']}/role", headers=hdr, json={"role": "admin"}).status_code == 403
    assert client.post("/api/agent/run", headers=hdr).status_code == 403
    assert client.get("/api/feedback", headers=hdr).status_code == 403


def test_unauthorized_role_change_by_manager(env):
    client = env["client"]
    hdr, _, _ = _login_headers(client, "maya@workbalance.io", "ManagerPassword@1")
    res = client.patch(f"/api/users/{env['emp1_user']['id']}/role", headers=hdr, json={"role": "admin"})
    assert res.status_code == 403


def test_deactivated_account_blocked_and_session_revoked(env):
    client = env["client"]
    admin_hdr, _, _ = _login_headers(client, "admin@workbalance.io", "AdminPassword@1")
    emp_hdr, _, emp_login_res = _login_headers(client, "bala@workbalance.io", "EmployeePassword@1")
    emp_csrf = emp_login_res.cookies[auth.CSRF_COOKIE_NAME]

    # Admin deactivates Bala
    deact = client.patch(f"/api/users/{env['emp2_user']['id']}/status", headers=admin_hdr, json={"is_active": False})
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    # Existing token and refresh session are immediately blocked
    assert client.get("/api/auth/me", headers=emp_hdr).status_code == 403
    assert client.post("/api/auth/refresh", headers={"X-CSRF-Token": emp_csrf}).status_code == 401

    # New login attempt is blocked with 403
    relogin = client.post("/api/auth/login", json={"email": "bala@workbalance.io", "password": "EmployeePassword@1"})
    assert relogin.status_code == 403


def test_change_password_flow(env):
    client = env["client"]
    hdr, _, _ = _login_headers(client, "arun@workbalance.io", "EmployeePassword@1")
    chg = client.post("/api/auth/change-password", headers=hdr, json={"current_password": "EmployeePassword@1", "new_password": "NewStrong@Password2"})
    assert chg.status_code == 200

    assert client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "EmployeePassword@1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "arun@workbalance.io", "password": "NewStrong@Password2"}).status_code == 200
