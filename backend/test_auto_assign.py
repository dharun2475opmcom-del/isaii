"""Tests SQLite persistence, admin employee registration, and automatic agent task assignment."""
import os
import sqlite3
import tempfile
from unittest.mock import MagicMock, patch

os.environ["GEMINI_API_KEY"] = ""
os.environ["WORKBALANCE_DB_PATH"] = ":memory:"
os.environ["WORKBALANCE_DISABLE_DOTENV"] = "1"
os.environ["SMTP_HOST"] = ""

from agent import AgentError, WorkBalanceAgent
from database import Database
import main


def test_sqlite_persistence_and_auto_assign():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = os.path.join(tmp, "test_wb.db")
        ag = WorkBalanceAgent(db_path=db_file)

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
        ag_reloaded = WorkBalanceAgent(db_path=db_file)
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

        db = Database(db_file)
        task = db.get_task("old1")
        assert task["name"] == "Legacy task"
        project = db.get_project(task["project_id"])
        assert project["status"] == "active"
        assert project["name"] == "Existing Work"
        db.close()


def test_api_handlers():
    with tempfile.TemporaryDirectory() as tmp:
        db_file = os.path.join(tmp, "api_wb.db")
        main.agent.close()
        main.agent = WorkBalanceAgent(db_path=db_file)

        h = main.health()
        assert h["status"] == "ok"
        assert h["database"] == "sqlite"

        created_project = main.add_project(main.ProjectIn(name="Rust Migration", client="Internal"))
        assert created_project["status"] == "active"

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
            )
        )
        assert body["name"] == "Sneha"
        assert body["auto_assignment"]["assigned_count"] >= 1
        assert any(m["task"] == "ML Integration" for m in body["auto_assignment"]["moves"])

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
            )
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
            )
        )
        rust_task = next(t for t in main.state()["tasks"] if t["name"] == "Rust Worker")
        assert rust_task["assignee"] == new_emp["id"]

        hist = main.get_history()
        assert len(hist) >= 2
        assert hist[0]["decision"] == "auto_assigned"

        fb = main.feedback()
        assert len(fb["history"]) >= 2

        em_resp = main.emails()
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
                )
            )
            assert smtp_inst.send_message.called
            assert main.emails()["emails"][0]["status"] == "sent"
            assert main.emails()["emails"][0]["recipient_email"] == "karan@workbalance.io"
            # Resend previously simulated emails for Sneha now that SMTP is configured
            resend_res = main.resend_pending_emails()
            assert resend_res["attempted"] >= 1
            assert resend_res["sent"] == resend_res["attempted"]
        os.environ["SMTP_HOST"] = ""

        main.reset()
        st = main.state()
        assert len(st["employees"]) == 4
        assert len(st["projects"]) == 1
        assert len(main.emails()["emails"]) == 0
        main.agent.close()


if __name__ == "__main__":
    test_sqlite_persistence_and_auto_assign()
    test_project_scoped_work_and_progress()
    test_existing_database_migration_links_legacy_tasks()
    test_api_handlers()
    print("ALL AUTO-ASSIGN & SQLITE TESTS PASSED")
