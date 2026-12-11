"""Tests SQLite persistence, admin employee registration, and automatic agent task assignment."""
import os
import sqlite3
import tempfile
import uuid
from unittest.mock import MagicMock, patch

os.environ["GEMINI_API_KEY"] = ""
os.environ["WORKBALANCE_DISABLE_DOTENV"] = "1"
os.environ["SMTP_HOST"] = ""

from agent import AgentError, WorkBalanceAgent
import auth
from sqlite_legacy import Database as LegacyDatabase
import email_service
from test_fixtures import SAMPLE_EMPLOYEES, SAMPLE_PROJECTS, SAMPLE_TASKS, seed_sample_workload
import main


def test_sqlite_persistence_and_auto_assign():
    with tempfile.TemporaryDirectory() as tmp:
        database_name = f"test_wb_{uuid.uuid4().hex}"
        ag = WorkBalanceAgent(database_name=database_name)
        seed_sample_workload(ag)

        # 1) Add an unassigned Go task
        t_go = ag.add_task(
            {
                "name": "Auth Microservice",
                "skill": "Go",
                "project_id": ag.projects[0]["id"],
                "hours": 10,
                "assignee": "",
                "deadline_days": 4,
                "priority": "High",
            }
        )
        assert t_go["assignee"] == ""

        # 2) Admin registers a new employee with Python, ML, Go skills
        res = ag.register_employee(
            {
                "name": "Priya",
                "email": "priya@workbalance.io",
                "role": "Staff Engineer",
                "department": "Engineering",
                "experience": "Senior",
                "skills": ["Python", "ML", "Go"],
                "capacity": 40,
                "other_hours": 0,
            },
            auto_assign=True,
        )
        emp = res["employee"]
        auto = res["auto_assignment"]
        print("AUTO-ASSIGN RESULT:", auto["message"])
        assert emp["name"] == "Priya"
        assert emp["role"] == "Staff Engineer"
        assert auto["assigned_count"] >= 2

        moved_tasks = {m["task"]: m for m in auto["moves"]}
        # Unassigned Go task and mismatched ML Integration should both be auto-assigned to Priya
        assert "Auth Microservice" in moved_tasks
        assert "ML Integration" in moved_tasks
        assert moved_tasks["Auth Microservice"]["to_id"] == emp["id"]
        assert moved_tasks["ML Integration"]["to_id"] == emp["id"]

        # 3) Reload agent from the same SQLite DB file to verify persistence
        ag_reloaded = WorkBalanceAgent(database_name=database_name)
        reloaded_emp = ag_reloaded.emp(emp["id"])
        assert reloaded_emp is not None
        assert reloaded_emp["email"] == "priya@workbalance.io"
        assert ag_reloaded.task(t_go["id"])["assignee"] == emp["id"]
        assert ag_reloaded.task("t3")["assignee"] == emp["id"]
        assert any(h["decision"] == "auto_assigned" for h in ag_reloaded.history)
        assert len(ag_reloaded.emails) == auto["assigned_count"]
        assert all(em["recipient_email"] == "priya@workbalance.io" for em in ag_reloaded.emails)
        assert all(em["status"] == "simulated" for em in ag_reloaded.emails)

        # 4) Register employee with no matching skill/capacity room -> 0 assignments, no error
        res_rust = ag_reloaded.register_employee(
            {
                "name": "Vikram",
                "email": "vikram@workbalance.io",
                "role": "Systems Dev",
                "department": "Platform",
                "experience": "Mid",
                "skills": ["Rust"],
                "capacity": 40,
                "other_hours": 0,
            },
            auto_assign=True,
        )
        assert res_rust["auto_assignment"]["assigned_count"] == 0

        # 5) Register employee with Python skill but insufficient free capacity (only 4h free)
        res_lowcap = ag_reloaded.register_employee(
            {
                "name": "Ananya",
                "skills": ["Python"],
                "capacity": 20,
                "other_hours": 16,
            },
            auto_assign=True,
        )
        assert res_lowcap["auto_assignment"]["assigned_count"] == 0
        ag.close()
        ag_reloaded.close()


def test_project_scoped_work_and_progress():
    ag = WorkBalanceAgent()
    try:
        ag.add_task(
            {
                "name": "Unlinked task",
                "skill": "Python",
                "hours": 1,
                "deadline_days": 1,
            }
        )
        raise AssertionError("Tasks must belong to a project")
    except AgentError as exc:
        assert exc.status == 400

    project = ag.add_project(
        {
            "name": "Customer Portal",
            "client": "Example Co",
            "description": "Deliver the customer portal.",
            "start_date": "2026-06-01",
            "due_date": "2026-12-31",
            "status": "active",
        }
    )
    task = ag.add_task(
        {
            "name": "Portal API",
            "skill": "Python",
            "project_id": project["id"],
            "hours": 6,
            "assignee": "",
            "deadline_days": 4,
            "priority": "High",
        }
    )

    proposal = ag.run()
    assert any(item["task_id"] == task["id"] for item in proposal["matching"])
    assert next(item for item in proposal["matching"] if item["task_id"] == task["id"])["project_id"] == project["id"]

    try:
        ag.update_project(project["id"], {**project, "status": "completed"})
        raise AssertionError("A project with pending tasks must not be completed")
    except AgentError as exc:
        assert exc.status == 409

    ag.complete(task["id"], actual_days=2, actual_hours=6)
    completed = ag.update_project(project["id"], {**project, "status": "completed"})
    assert completed["status"] == "completed"
    try:
        ag.add_task(
            {
                "name": "Late addition",
                "skill": "Python",
                "project_id": project["id"],
                "hours": 1,
                "deadline_days": 1,
            }
        )
        raise AssertionError("Completed projects must not accept new tasks")
    except AgentError as exc:
        assert exc.status == 409
    overview = next(item for item in ag.project_overview() if item["id"] == project["id"])
    assert overview["completed_tasks"] == 1
    assert overview["pending_tasks"] == 0
    assert overview["progress"] == 100

    proposal = ag.run()
    assert all(item["task_id"] != task["id"] for item in proposal["matching"])
    ag.close()


def test_new_agent_starts_without_demo_workload():
    ag = WorkBalanceAgent()
    try:
        assert ag.employees == []
        assert ag.projects == []
        assert ag.tasks == []
        assert ag.analyze()["summary"]["employees"] == 0
    finally:
        ag.close()


def test_existing_database_migration_links_legacy_tasks():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = os.path.join(tmp, "legacy.db")
        conn = sqlite3.connect(db_file)
        conn.execute(
            """
            CREATE TABLE tasks (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, skill TEXT NOT NULL,
                hours REAL NOT NULL, assignee TEXT NOT NULL DEFAULT '',
                deadline_days REAL NOT NULL, priority TEXT NOT NULL DEFAULT 'Medium',
                status TEXT NOT NULL DEFAULT 'open', actual_days REAL, actual_hours REAL
            )
            """
        )
        conn.execute(
            "INSERT INTO tasks (id, name, skill, hours, assignee, deadline_days, priority, status) "
            "VALUES ('old1', 'Legacy task', 'Python', 4, '', 3, 'High', 'open')"
        )
        conn.commit()
        conn.close()

        db = LegacyDatabase(db_file)
        task = db.get_task("old1")
        assert task["name"] == "Legacy task"
        project = db.get_project(task["project_id"])
        assert project["status"] == "active"
        assert project["name"] == "Existing Work"
        db.close()


def test_demo_data_migration_preserves_custom_workload():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = os.path.join(tmp, "demo_migration.db")
        db = LegacyDatabase(db_file)
        db.reset_seed(
            SAMPLE_EMPLOYEES,
            SAMPLE_PROJECTS,
            SAMPLE_TASKS,
            {"e": 4, "pr": 1, "t": 5, "d": 0, "p": 0, "m": 0},
        )
        custom_employee = db.insert_employee(
            {
                "id": "e-custom",
                "name": "Custom Employee",
                "email": "custom@example.test",
                "role": "Engineer",
                "department": "Engineering",
                "experience": "Mid",
                "skills": ["Python"],
                "capacity": 40,
                "other_hours": 0,
            }
        )
        custom_project = db.insert_project(
            {"id": "pr-custom", "name": "Custom Project", "status": "active"}
        )
        db.insert_task(
            {
                "id": "t-custom",
                "name": "Custom Task",
                "skill": "Python",
                "project_id": custom_project["id"],
                "hours": 4,
                "assignee": custom_employee["id"],
                "deadline_days": 3,
                "priority": "Medium",
            }
        )
        with db._conn:
            db._conn.execute("DELETE FROM schema_migrations WHERE version = 4")
        db.close()

        migrated = LegacyDatabase(db_file)
        try:
            assert migrated.get_employee("e-custom") is not None
            assert migrated.get_employee("e1") is None
            assert migrated.get_task("t1") is None
            assert any(task["name"] == "Custom Task" for task in migrated.get_tasks())
            assert migrated.get_project("pr1") is None
            assert migrated.get_project(custom_project["id"]) is not None
        finally:
            migrated.close()


def test_empty_migrated_placeholder_project_is_removed():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = os.path.join(tmp, "placeholder_migration.db")
        db = LegacyDatabase(db_file)
        db.insert_project(
            {
                "id": "pr-migrated",
                "name": "Existing Work",
                "client": "",
                "description": "Migrated tasks from the previous version.",
                "status": "active",
            }
        )
        with db._conn:
            db._conn.execute("DELETE FROM schema_migrations WHERE version = 5")
        db.close()

        migrated = LegacyDatabase(db_file)
        try:
            assert migrated.get_project("pr-migrated") is None
        finally:
            migrated.close()


def test_api_handlers():
    with tempfile.TemporaryDirectory() as tmp:
        db_name = f"api_wb_{uuid.uuid4().hex}"
        main.agent.close()
        main.agent = WorkBalanceAgent(database_name=db_name)
        seed_sample_workload(main.agent)
        db = main.agent.db
        admin_user = db.insert_user(
            {
                "id": db.next_id("u"),
                "full_name": "Test Admin",
                "email": "admin@workbalance.io",
                "password_hash": auth.hash_password("Admin@1234"),
                "role": "admin",
                "department": "Administration",
                "job_title": "Admin",
                "employee_code": None,
                "employee_id": None,
                "is_active": True,
                "created_at": "2026-01-01T00:00:00",
                "updated_at": "2026-01-01T00:00:00",
                "last_login_at": None,
            }
        )

        h = main.health(db=db)
        assert h["status"] == "ok"
        assert h["database"] == "mongodb"

        created_project = main.add_project(main.ProjectIn(name="Rust Migration", client="Internal"), current_user=admin_user, db=db)
        assert created_project["status"] == "active"

        with patch("email_service.send_email_message", wraps=email_service.send_email_message) as send_mock:
            body = main.add_employee(
                main.EmployeeIn(
                    name="Sneha",
                    email="sneha@workbalance.io",
                    role="ML Engineer",
                    department="Data & AI",
                    experience="Senior",
                    skills=["ML", "Python"],
                    capacity=40,
                    other_hours=0,
                    auto_assign=True,
                ),
                current_user=admin_user,
                db=db,
            )
        assert body["name"] == "Sneha"
        assert body["auto_assignment"]["assigned_count"] >= 1
        assert any(m["task"] == "ML Integration" for m in body["auto_assignment"]["moves"])
        assert auth.check_password_strength(body["login_credentials"]["temporary_password"])[0]
        assert body["credential_email"]["status"] == "simulated"
        credential_email_call = send_mock.call_args_list[0]
        assert credential_email_call.args[0] == "sneha@workbalance.io"
        assert "Temporary password: " + body["login_credentials"]["temporary_password"] in credential_email_call.args[2]
        linked_user = db.get_user_by_email("sneha@workbalance.io")
        assert linked_user["employee_id"] == body["id"]
        assert linked_user["must_change_password"] is True

        # Add an unassigned Rust task, then trigger manual auto-assign for a new Rust employee
        new_emp = main.add_employee(
            main.EmployeeIn(
                name="Karan",
                email="karan@workbalance.io",
                role="Rust Engineer",
                department="Systems",
                experience="Mid",
                skills=["Rust"],
                capacity=40,
                other_hours=0,
                auto_assign=True,
            ),
            current_user=admin_user,
            db=db,
        )
        assert new_emp["auto_assignment"]["assigned_count"] == 0

        main.add_task(
            main.TaskIn(
                name="Rust Worker",
                skill="Rust",
                project_id=main.agent.projects[0]["id"],
                hours=8,
                assignee="",
                deadline_days=4,
                priority="High",
                auto_assign=True,
            ),
            current_user=admin_user,
            db=db,
        )
        rust_task = next(t for t in main.state(current_user=admin_user, db=db)["tasks"] if t["name"] == "Rust Worker")
        assert rust_task["assignee"] == new_emp["id"]

        hist = main.get_history(current_user=admin_user, db=db)
        assert len(hist) >= 2
        assert hist[0]["decision"] == "auto_assigned"

        fb = main.feedback(current_user=admin_user, db=db)
        assert len(fb["history"]) >= 2

        em_resp = main.emails(current_user=admin_user, db=db)
        assert em_resp["smtp_configured"] is False
        assert len(em_resp["emails"]) >= 2
        assert any(e["recipient_email"] == "sneha@workbalance.io" for e in em_resp["emails"])

        # Test real SMTP path via mock
        os.environ["SMTP_HOST"] = "smtp.example.com"
        os.environ["SMTP_PORT"] = "587"
        os.environ["SMTP_USER"] = "bot@workbalance.io"
        os.environ["SMTP_PASS"] = "secret"
        with patch("email_service.smtplib.SMTP") as mock_smtp:
            smtp_inst = MagicMock()
            mock_smtp.return_value.__enter__.return_value = smtp_inst
            main.add_task(
                main.TaskIn(
                    name="Rust Telemetry",
                    skill="Rust",
                    project_id=main.agent.projects[0]["id"],
                    hours=6,
                    assignee="",
                    deadline_days=3,
                    priority="High",
                    auto_assign=True,
                ),
                current_user=admin_user,
                db=db,
            )
            assert smtp_inst.send_message.called
            assert main.emails(current_user=admin_user, db=db)["emails"][0]["status"] == "sent"
            assert main.emails(current_user=admin_user, db=db)["emails"][0]["recipient_email"] == "karan@workbalance.io"
            # Resend previously simulated emails for Sneha now that SMTP is configured
            resend_res = main.resend_pending_emails(current_user=admin_user)
            assert resend_res["attempted"] >= 1
            assert resend_res["sent"] == resend_res["attempted"]
        os.environ["SMTP_HOST"] = ""

        main.reset(current_user=admin_user, db=db)
        st = main.state(current_user=admin_user, db=db)
        assert st["employees"] == []
        assert st["projects"] == []
        assert st["tasks"] == []
        assert db.get_user(admin_user["id"]) is not None
        assert len(main.emails(current_user=admin_user, db=db)["emails"]) == 0
        main.agent.close()


if __name__ == "__main__":
    test_sqlite_persistence_and_auto_assign()
    test_project_scoped_work_and_progress()
    test_existing_database_migration_links_legacy_tasks()
    test_api_handlers()
    print("ALL AUTO-ASSIGN & SQLITE TESTS PASSED")
