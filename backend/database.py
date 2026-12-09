"""SQLite persistence layer and non-destructive schema migrations for WorkBalance."""
from datetime import datetime
import json
import os
import sqlite3
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = os.getenv(
    "WORKBALANCE_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "workbalance.db"),
)

_DEMO_EMPLOYEES = (
    ("e1", "Arun", "arun@workbalance.io"),
    ("e2", "Bala", "bala@workbalance.io"),
    ("e3", "Kavi", "kavi@workbalance.io"),
    ("e4", "Divya", "divya@workbalance.io"),
)
_DEMO_TASKS = (
    ("t1", "Backend API"),
    ("t2", "Dashboard"),
    ("t3", "ML Integration"),
    ("t4", "UI Design"),
    ("t5", "Data Processing"),
)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Database:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._init_schema()
        self._run_migrations()

    def _init_schema(self):
        with self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS employees (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT '',
                    department TEXT NOT NULL DEFAULT '',
                    experience TEXT NOT NULL DEFAULT '',
                    skills_json TEXT NOT NULL,
                    capacity REAL NOT NULL,
                    other_hours REAL NOT NULL DEFAULT 0,
                    joined_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    client TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    start_date TEXT NOT NULL DEFAULT '',
                    due_date TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL DEFAULT '',
                    name TEXT NOT NULL,
                    skill TEXT NOT NULL,
                    hours REAL NOT NULL,
                    assignee TEXT NOT NULL DEFAULT '',
                    deadline_days REAL NOT NULL,
                    priority TEXT NOT NULL DEFAULT 'Medium',
                    status TEXT NOT NULL DEFAULT 'open',
                    progress INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    actual_days REAL,
                    actual_hours REAL
                );

                CREATE TABLE IF NOT EXISTS decisions (
                    id TEXT PRIMARY KEY,
                    proposal_id TEXT,
                    decided_at TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    strategy TEXT,
                    note TEXT NOT NULL DEFAULT '',
                    moves_json TEXT NOT NULL,
                    before_json TEXT NOT NULL,
                    projected_json TEXT,
                    actual_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS emails (
                    id TEXT PRIMARY KEY,
                    sent_at TEXT NOT NULL,
                    employee_id TEXT NOT NULL,
                    employee_name TEXT NOT NULL,
                    recipient_email TEXT NOT NULL DEFAULT '',
                    task_id TEXT NOT NULL,
                    task_name TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    error TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('admin', 'manager', 'employee')),
                    department TEXT NOT NULL DEFAULT '',
                    job_title TEXT NOT NULL DEFAULT '',
                    employee_code TEXT,
                    employee_id TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    must_change_password INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_login_at TEXT,
                    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS user_sessions (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    refresh_token_hash TEXT NOT NULL UNIQUE,
                    expires_at TEXT NOT NULL,
                    revoked_at TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id TEXT PRIMARY KEY,
                    actor_user_id TEXT,
                    action TEXT NOT NULL,
                    target_type TEXT NOT NULL DEFAULT '',
                    target_id TEXT NOT NULL DEFAULT '',
                    details TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS project_managers (
                    project_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    assigned_at TEXT NOT NULL,
                    PRIMARY KEY (project_id, user_id),
                    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS employee_feedback (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    employee_id TEXT,
                    category TEXT NOT NULL DEFAULT 'workload',
                    subject TEXT NOT NULL,
                    message TEXT NOT NULL,
                    is_confidential INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                """
            )

    def _table_columns(self, table: str) -> set:
        rows = self._conn.execute(f"PRAGMA table_info({table})").fetchall()
        return {r["name"] for r in rows}

    def _record_migration(self, version: int, name: str):
        self._conn.execute(
            "INSERT OR IGNORE INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
            (version, name, _now_iso()),
        )

    def _run_migrations(self):
        """Apply schema updates and remove only the known default demo records."""
        with self._conn:
            # Migration 1: ensure tasks.project_id exists and legacy tasks are linked to an active project
            task_cols = self._table_columns("tasks")
            if "project_id" not in task_cols:
                self._conn.execute("ALTER TABLE tasks ADD COLUMN project_id TEXT NOT NULL DEFAULT ''")
            unlinked = self._conn.execute(
                "SELECT COUNT(*) AS cnt FROM tasks WHERE project_id IS NULL OR project_id = ''"
            ).fetchone()
            if unlinked["cnt"] > 0:
                existing_proj = self._conn.execute(
                    "SELECT id FROM projects WHERE id = 'pr-migrated'"
                ).fetchone()
                if not existing_proj:
                    self._conn.execute(
                        """
                        INSERT INTO projects (id, name, client, description, start_date, due_date, status, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            "pr-migrated",
                            "Existing Work",
                            "Migrated",
                            "Existing tasks migrated before project tracking.",
                            "",
                            "",
                            "active",
                            _now_iso(),
                        ),
                    )
                self._conn.execute(
                    "UPDATE tasks SET project_id = 'pr-migrated' WHERE project_id IS NULL OR project_id = ''"
                )
            self._record_migration(1, "link_legacy_tasks_to_project")

            # Migration 2: task progress & notes columns for employee task progress updates
            task_cols = self._table_columns("tasks")
            if "progress" not in task_cols:
                self._conn.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER NOT NULL DEFAULT 0")
            if "notes" not in task_cols:
                self._conn.execute("ALTER TABLE tasks ADD COLUMN notes TEXT NOT NULL DEFAULT ''")
            self._record_migration(2, "add_task_progress_and_notes")

            # Migration 3: indexes for users, sessions, audit_logs, and tasks
            self._conn.executescript(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_users_employee_code
                    ON users(employee_code) WHERE employee_code IS NOT NULL AND employee_code != '';
                CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
                CREATE INDEX IF NOT EXISTS idx_user_sessions_user ON user_sessions(user_id);
                CREATE INDEX IF NOT EXISTS idx_audit_logs_actor ON audit_logs(actor_user_id);
                CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
                CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks(assignee);
                """
            )
            self._record_migration(3, "rbac_indexes_and_constraints")

            migration = self._conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = 4"
            ).fetchone()
            if not migration:
                self._remove_legacy_demo_data()
                self._record_migration(4, "remove_default_demo_workload")

            migration = self._conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = 5"
            ).fetchone()
            if not migration:
                self._remove_orphaned_migrated_project()
                self._record_migration(5, "remove_empty_legacy_project_placeholder")

            migration = self._conn.execute(
                "SELECT 1 FROM schema_migrations WHERE version = 6"
            ).fetchone()
            if not migration:
                user_cols = self._table_columns("users")
                if "must_change_password" not in user_cols:
                    self._conn.execute(
                        "ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0"
                    )
                self._record_migration(6, "require_temporary_password_change")

    def _remove_legacy_demo_data(self):
        demo_task_ids = set()
        removed_demo_data = False
        for task_id, task_name in _DEMO_TASKS:
            row = self._conn.execute(
                "SELECT name FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if row and row["name"] == task_name:
                self._conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
                self._conn.execute("DELETE FROM emails WHERE task_id = ?", (task_id,))
                demo_task_ids.add(task_id)
                removed_demo_data = True

        def references_demo_task(value):
            if isinstance(value, dict):
                return any(
                    (
                        key in ("id", "task_id")
                        and isinstance(item, str)
                        and item in demo_task_ids
                    )
                    or references_demo_task(item)
                    for key, item in value.items()
                )
            if isinstance(value, list):
                return any(references_demo_task(item) for item in value)
            return False

        for row in self._conn.execute(
            "SELECT id, moves_json, before_json, projected_json, actual_json FROM decisions"
        ).fetchall():
            snapshots = (
                row["moves_json"],
                row["before_json"],
                row["projected_json"],
                row["actual_json"],
            )
            if any(
                snapshot and references_demo_task(json.loads(snapshot))
                for snapshot in snapshots
            ):
                self._conn.execute("DELETE FROM decisions WHERE id = ?", (row["id"],))
                removed_demo_data = True

        for employee_id, name, email in _DEMO_EMPLOYEES:
            row = self._conn.execute(
                "SELECT name, email FROM employees WHERE id = ?", (employee_id,)
            ).fetchone()
            if (
                row
                and row["name"] == name
                and row["email"].strip().lower() == email
                and not self._conn.execute(
                    "SELECT 1 FROM tasks WHERE assignee = ? LIMIT 1", (employee_id,)
                ).fetchone()
            ):
                self._conn.execute("DELETE FROM employees WHERE id = ?", (employee_id,))
                removed_demo_data = True

        result = self._conn.execute(
            """
            DELETE FROM projects
            WHERE id = 'pr1' AND name = 'WorkBalance Platform Launch'
              AND NOT EXISTS (SELECT 1 FROM tasks WHERE project_id = projects.id)
            """
        )
        removed_demo_data = removed_demo_data or result.rowcount > 0
        result = self._conn.execute(
            """
            DELETE FROM projects
            WHERE id = 'pr-migrated' AND name = 'Existing Work'
              AND client = 'Migrated'
              AND description = 'Existing tasks migrated before project tracking.'
              AND NOT EXISTS (SELECT 1 FROM tasks WHERE project_id = projects.id)
            """
        )
        removed_demo_data = removed_demo_data or result.rowcount > 0
        if removed_demo_data:
            self._conn.execute("DELETE FROM meta WHERE key IN ('proposal', 'baseline')")

    def _remove_orphaned_migrated_project(self):
        self._conn.execute(
            """
            DELETE FROM projects
            WHERE id = 'pr-migrated' AND name = 'Existing Work'
              AND NOT EXISTS (SELECT 1 FROM tasks WHERE project_id = projects.id)
            """
        )

    def is_empty(self) -> bool:
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM employees").fetchone()
        has_meta = self._conn.execute("SELECT COUNT(*) AS cnt FROM meta WHERE key = 'seq'").fetchone()
        return row["cnt"] == 0 and has_meta["cnt"] == 0

    def reset_seed(
        self,
        employees: List[Dict[str, Any]],
        projects: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        seq: Dict[str, int],
    ):
        """Replace workload data while preserving user accounts, sessions, and audit logs."""
        with self._conn:
            r_seq = self._conn.execute("SELECT value FROM meta WHERE key = 'seq'").fetchone()
            old_seq = json.loads(r_seq["value"]) if r_seq else {}
            merged_seq = {
                **seq,
                "e": old_seq.get("e", seq.get("e", 0)),
                "pr": old_seq.get("pr", seq.get("pr", 0)),
                "t": old_seq.get("t", seq.get("t", 0)),
                "d": old_seq.get("d", seq.get("d", 0)),
                "p": old_seq.get("p", seq.get("p", 0)),
                "m": old_seq.get("m", seq.get("m", 0)),
                "u": old_seq.get("u", 0),
                "s": old_seq.get("s", 0),
                "a": old_seq.get("a", 0),
                "fb": old_seq.get("fb", 0),
            }
            # Clear project_managers first to avoid FK issues when projects are reset, then re-seed domain data
            self._conn.execute("DELETE FROM project_managers")
            self._conn.execute("UPDATE users SET employee_id = NULL")
            self._conn.execute("DELETE FROM decisions")
            self._conn.execute("DELETE FROM emails")
            self._conn.execute("DELETE FROM tasks")
            self._conn.execute("DELETE FROM projects")
            self._conn.execute("DELETE FROM employees")
            self._conn.execute("DELETE FROM meta")
            for e in employees:
                self._insert_employee_conn(e)
            for p in projects:
                self._insert_project_conn(p)
            for t in tasks:
                self._insert_task_conn(t)
            # Re-link existing users whose email matches a seeded employee
            self._conn.execute(
                """
                UPDATE users
                SET employee_id = (
                    SELECT e.id FROM employees e WHERE LOWER(e.email) = LOWER(users.email) LIMIT 1
                )
                WHERE EXISTS (
                    SELECT 1 FROM employees e WHERE LOWER(e.email) = LOWER(users.email)
                )
                """
            )
            self._set_meta_conn("seq", merged_seq)
            self._set_meta_conn("version", 0)
            self._set_meta_conn("proposal", None)

    def _insert_employee_conn(self, e: Dict[str, Any]):
        self._conn.execute(
            """
            INSERT INTO employees (id, name, email, role, department, experience, skills_json, capacity, other_hours, joined_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                e["id"],
                e["name"],
                e.get("email", ""),
                e.get("role", ""),
                e.get("department", ""),
                e.get("experience", ""),
                json.dumps(e.get("skills", [])),
                float(e["capacity"]),
                float(e.get("other_hours", 0)),
                e.get("joined_at", ""),
            ),
        )

    def _insert_project_conn(self, p: Dict[str, Any]):
        self._conn.execute(
            """
            INSERT INTO projects (id, name, client, description, start_date, due_date, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                p["id"],
                p["name"],
                p.get("client", ""),
                p.get("description", ""),
                p.get("start_date", ""),
                p.get("due_date", ""),
                p.get("status", "active"),
                p.get("created_at", _now_iso()),
            ),
        )

    def _insert_task_conn(self, t: Dict[str, Any]):
        self._conn.execute(
            """
            INSERT INTO tasks (id, project_id, name, skill, hours, assignee, deadline_days, priority, status, progress, notes, actual_days, actual_hours)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                t["id"],
                t.get("project_id", ""),
                t["name"],
                t["skill"],
                float(t["hours"]),
                t.get("assignee") or "",
                float(t["deadline_days"]),
                t.get("priority", "Medium"),
                t.get("status", "open"),
                int(t.get("progress", 100 if t.get("status") == "done" else 0)),
                t.get("notes", ""),
                t.get("actual_days"),
                t.get("actual_hours"),
            ),
        )

    def _row_to_employee(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "email": r["email"],
            "role": r["role"],
            "department": r["department"],
            "experience": r["experience"],
            "skills": json.loads(r["skills_json"]),
            "capacity": r["capacity"],
            "other_hours": r["other_hours"],
            "joined_at": r["joined_at"],
        }

    def _row_to_project(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "name": r["name"],
            "client": r["client"],
            "description": r["description"],
            "start_date": r["start_date"],
            "due_date": r["due_date"],
            "status": r["status"],
            "created_at": r["created_at"],
        }

    def _row_to_task(self, r: sqlite3.Row) -> Dict[str, Any]:
        d = {
            "id": r["id"],
            "project_id": r["project_id"],
            "name": r["name"],
            "skill": r["skill"],
            "hours": r["hours"],
            "assignee": r["assignee"],
            "deadline_days": r["deadline_days"],
            "priority": r["priority"],
            "status": r["status"],
            "progress": r["progress"],
            "notes": r["notes"],
        }
        if r["actual_days"] is not None:
            d["actual_days"] = r["actual_days"]
        if r["actual_hours"] is not None:
            d["actual_hours"] = r["actual_hours"]
        return d

    def _row_to_decision(self, r: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": r["id"],
            "proposal_id": r["proposal_id"],
            "decided_at": r["decided_at"],
            "decision": r["decision"],
            "strategy": r["strategy"],
            "note": r["note"],
            "moves": json.loads(r["moves_json"]),
            "before": json.loads(r["before_json"]),
            "projected": json.loads(r["projected_json"]) if r["projected_json"] else None,
            "actual": json.loads(r["actual_json"]),
        }

    def _row_to_user(self, r: sqlite3.Row, include_hash: bool = False) -> Dict[str, Any]:
        d = {
            "id": r["id"],
            "full_name": r["full_name"],
            "email": r["email"],
            "role": r["role"],
            "department": r["department"],
            "job_title": r["job_title"],
            "employee_code": r["employee_code"],
            "employee_id": r["employee_id"],
            "is_active": bool(r["is_active"]),
            "must_change_password": bool(r["must_change_password"]),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
            "last_login_at": r["last_login_at"],
        }
        if include_hash:
            d["password_hash"] = r["password_hash"]
        return d

    # ---- projects ----
    def get_projects(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM projects ORDER BY rowid ASC").fetchall()
        return [self._row_to_project(r) for r in rows]

    def get_project(self, pid: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone()
        return self._row_to_project(r) if r else None

    def insert_project(self, p: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._insert_project_conn(p)
        return self.get_project(p["id"])

    def update_project(self, pid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_project(pid)
        if not existing:
            return None
        merged = {**existing, **fields}
        with self._conn:
            self._conn.execute(
                """
                UPDATE projects
                SET name = ?, client = ?, description = ?, start_date = ?, due_date = ?, status = ?
                WHERE id = ?
                """,
                (
                    merged["name"],
                    merged.get("client", ""),
                    merged.get("description", ""),
                    merged.get("start_date", ""),
                    merged.get("due_date", ""),
                    merged.get("status", "active"),
                    pid,
                ),
            )
        return self.get_project(pid)

    def delete_project(self, pid: str):
        with self._conn:
            self._conn.execute("DELETE FROM projects WHERE id = ?", (pid,))

    # ---- project manager assignments ----
    def set_manager_projects(self, user_id: str, project_ids: List[str]):
        now = _now_iso()
        with self._conn:
            self._conn.execute("DELETE FROM project_managers WHERE user_id = ?", (user_id,))
            for pid in project_ids:
                self._conn.execute(
                    "INSERT OR IGNORE INTO project_managers (project_id, user_id, assigned_at) VALUES (?, ?, ?)",
                    (pid, user_id, now),
                )

    def assign_project_manager(self, project_id: str, user_id: str):
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO project_managers (project_id, user_id, assigned_at) VALUES (?, ?, ?)",
                (project_id, user_id, _now_iso()),
            )

    def get_manager_project_ids(self, user_id: str) -> List[str]:
        rows = self._conn.execute(
            "SELECT project_id FROM project_managers WHERE user_id = ? ORDER BY assigned_at ASC",
            (user_id,),
        ).fetchall()
        return [r["project_id"] for r in rows]

    def get_project_manager_ids(self, project_id: str) -> List[str]:
        rows = self._conn.execute(
            "SELECT user_id FROM project_managers WHERE project_id = ?",
            (project_id,),
        ).fetchall()
        return [r["user_id"] for r in rows]

    # ---- employees ----
    def get_employees(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM employees ORDER BY rowid ASC").fetchall()
        return [self._row_to_employee(r) for r in rows]

    def get_employee(self, eid: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM employees WHERE id = ?", (eid,)).fetchone()
        return self._row_to_employee(r) if r else None

    def get_employee_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        if not email:
            return None
        r = self._conn.execute(
            "SELECT * FROM employees WHERE LOWER(email) = LOWER(?) LIMIT 1",
            (email.strip(),),
        ).fetchone()
        return self._row_to_employee(r) if r else None

    def insert_employee(self, e: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._insert_employee_conn(e)
        return self.get_employee(e["id"])

    def update_employee(self, eid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_employee(eid)
        if not existing:
            return None
        merged = {**existing, **fields}
        with self._conn:
            self._conn.execute(
                """
                UPDATE employees
                SET name = ?, email = ?, role = ?, department = ?, experience = ?,
                    skills_json = ?, capacity = ?, other_hours = ?
                WHERE id = ?
                """,
                (
                    merged["name"],
                    merged.get("email", ""),
                    merged.get("role", ""),
                    merged.get("department", ""),
                    merged.get("experience", ""),
                    json.dumps(merged.get("skills", [])),
                    float(merged["capacity"]),
                    float(merged.get("other_hours", 0)),
                    eid,
                ),
            )
        return self.get_employee(eid)

    def delete_employee(self, eid: str):
        with self._conn:
            self._conn.execute("DELETE FROM employees WHERE id = ?", (eid,))

    # ---- tasks ----
    def get_tasks(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM tasks ORDER BY rowid ASC").fetchall()
        return [self._row_to_task(r) for r in rows]

    def get_task(self, tid: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM tasks WHERE id = ?", (tid,)).fetchone()
        return self._row_to_task(r) if r else None

    def insert_task(self, t: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._insert_task_conn(t)
        return self.get_task(t["id"])

    def update_task(self, tid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_task(tid)
        if not existing:
            return None
        merged = {**existing, **fields}
        with self._conn:
            self._conn.execute(
                """
                UPDATE tasks
                SET project_id = ?, name = ?, skill = ?, hours = ?, assignee = ?, deadline_days = ?,
                    priority = ?, status = ?, progress = ?, notes = ?, actual_days = ?, actual_hours = ?
                WHERE id = ?
                """,
                (
                    merged.get("project_id", ""),
                    merged["name"],
                    merged["skill"],
                    float(merged["hours"]),
                    merged.get("assignee") or "",
                    float(merged["deadline_days"]),
                    merged.get("priority", "Medium"),
                    merged.get("status", "open"),
                    int(merged.get("progress", 0)),
                    merged.get("notes", ""),
                    merged.get("actual_days"),
                    merged.get("actual_hours"),
                    tid,
                ),
            )
        return self.get_task(tid)

    def set_task_assignees(self, assignments: Dict[str, str]):
        with self._conn:
            for tid, eid in assignments.items():
                self._conn.execute("UPDATE tasks SET assignee = ? WHERE id = ?", (eid or "", tid))

    def delete_task(self, tid: str):
        with self._conn:
            self._conn.execute("DELETE FROM tasks WHERE id = ?", (tid,))

    # ---- decisions / history ----
    def get_history(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM decisions ORDER BY rowid ASC").fetchall()
        return [self._row_to_decision(r) for r in rows]

    def insert_decision(self, rec: Dict[str, Any]):
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO decisions (id, proposal_id, decided_at, decision, strategy, note, moves_json, before_json, projected_json, actual_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["id"],
                    rec.get("proposal_id"),
                    rec["decided_at"],
                    rec["decision"],
                    rec.get("strategy"),
                    rec.get("note", ""),
                    json.dumps(rec.get("moves", [])),
                    json.dumps(rec["before"]),
                    json.dumps(rec["projected"]) if rec.get("projected") else None,
                    json.dumps(rec["actual"]),
                ),
            )

    # ---- emails ----
    def insert_email(self, mail: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO emails (id, sent_at, employee_id, employee_name, recipient_email, task_id, task_name, subject, body, status, provider, error)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mail["id"],
                    mail["sent_at"],
                    mail["employee_id"],
                    mail["employee_name"],
                    mail.get("recipient_email", ""),
                    mail["task_id"],
                    mail["task_name"],
                    mail["subject"],
                    mail["body"],
                    mail["status"],
                    mail["provider"],
                    mail.get("error", ""),
                ),
            )
        return mail

    def get_emails(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM emails ORDER BY rowid DESC").fetchall()
        return [dict(r) for r in rows]

    def get_email(self, mid: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM emails WHERE id = ?", (mid,)).fetchone()
        return dict(r) if r else None

    def update_email_delivery(self, mid: str, recipient_email: str, status: str, provider: str, error: str, sent_at: str):
        with self._conn:
            self._conn.execute(
                """
                UPDATE emails
                SET recipient_email = ?, status = ?, provider = ?, error = ?, sent_at = ?
                WHERE id = ?
                """,
                (recipient_email, status, provider, error, sent_at, mid),
            )
        return self.get_email(mid)

    # ---- users (RBAC accounts) ----
    def get_users(self, role: Optional[str] = None, is_active: Optional[bool] = None) -> List[Dict[str, Any]]:
        clauses, params = [], []
        if role:
            clauses.append("role = ?")
            params.append(role)
        if is_active is not None:
            clauses.append("is_active = ?")
            params.append(1 if is_active else 0)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = self._conn.execute(f"SELECT * FROM users {where} ORDER BY created_at DESC, rowid DESC", params).fetchall()
        return [self._row_to_user(r) for r in rows]

    def get_user(self, uid: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return self._row_to_user(r, include_hash=include_hash) if r else None

    def get_user_by_email(self, email: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),)).fetchone()
        return self._row_to_user(r, include_hash=include_hash) if r else None

    def count_active_admins(self) -> int:
        r = self._conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin' AND is_active = 1").fetchone()
        return int(r["cnt"])

    def insert_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO users (
                    id, full_name, email, password_hash, role, department, job_title,
                    employee_code, employee_id, is_active, must_change_password,
                    created_at, updated_at, last_login_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["id"],
                    user["full_name"].strip(),
                    user["email"].strip().lower(),
                    user["password_hash"],
                    user["role"],
                    user.get("department", "").strip(),
                    user.get("job_title", "").strip(),
                    (user.get("employee_code") or "").strip() or None,
                    user.get("employee_id"),
                    1 if user.get("is_active", True) else 0,
                    1 if user.get("must_change_password", False) else 0,
                    user["created_at"],
                    user["updated_at"],
                    user.get("last_login_at"),
                ),
            )
        return self.get_user(user["id"])

    def update_user(self, uid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_user(uid, include_hash=True)
        if not existing:
            return None
        merged = {**existing, **fields, "updated_at": fields.get("updated_at", _now_iso())}
        emp_code = merged.get("employee_code")
        emp_code = emp_code.strip() if isinstance(emp_code, str) and emp_code.strip() else None
        with self._conn:
            self._conn.execute(
                """
                UPDATE users
                SET full_name = ?, email = ?, password_hash = ?, role = ?, department = ?,
                    job_title = ?, employee_code = ?, employee_id = ?, is_active = ?,
                    must_change_password = ?,
                    updated_at = ?, last_login_at = ?
                WHERE id = ?
                """,
                (
                    merged["full_name"].strip(),
                    merged["email"].strip().lower(),
                    merged["password_hash"],
                    merged["role"],
                    merged.get("department", "").strip(),
                    merged.get("job_title", "").strip(),
                    emp_code,
                    merged.get("employee_id"),
                    1 if merged.get("is_active", True) else 0,
                    1 if merged.get("must_change_password", False) else 0,
                    merged["updated_at"],
                    merged.get("last_login_at"),
                    uid,
                ),
            )
        return self.get_user(uid)

    # ---- user sessions ----
    def insert_session(self, session: Dict[str, Any]):
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO user_sessions (id, user_id, refresh_token_hash, expires_at, revoked_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session["id"],
                    session["user_id"],
                    session["refresh_token_hash"],
                    session["expires_at"],
                    session.get("revoked_at"),
                    session["created_at"],
                ),
            )

    def get_session_by_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute(
            "SELECT * FROM user_sessions WHERE refresh_token_hash = ?",
            (token_hash,),
        ).fetchone()
        return dict(r) if r else None

    def revoke_session(self, session_id: str):
        with self._conn:
            self._conn.execute(
                "UPDATE user_sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL",
                (_now_iso(), session_id),
            )

    def revoke_user_sessions(self, user_id: str, except_session_id: Optional[str] = None):
        with self._conn:
            if except_session_id:
                self._conn.execute(
                    "UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND id != ? AND revoked_at IS NULL",
                    (_now_iso(), user_id, except_session_id),
                )
            else:
                self._conn.execute(
                    "UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL",
                    (_now_iso(), user_id),
                )

    # ---- audit logs ----
    def insert_audit_log(self, entry: Dict[str, Any]):
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO audit_logs (id, actor_user_id, action, target_type, target_id, details, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry["id"],
                    entry.get("actor_user_id"),
                    entry["action"],
                    entry.get("target_type", ""),
                    entry.get("target_id", ""),
                    entry.get("details", ""),
                    entry.get("created_at", _now_iso()),
                ),
            )

    def get_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT a.*, u.full_name AS actor_name, u.email AS actor_email, u.role AS actor_role
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.actor_user_id
            ORDER BY a.rowid DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- employee confidential feedback ----
    def insert_employee_feedback(self, item: Dict[str, Any]) -> Dict[str, Any]:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO employee_feedback (id, user_id, employee_id, category, subject, message, is_confidential, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["id"],
                    item["user_id"],
                    item.get("employee_id"),
                    item.get("category", "workload"),
                    item["subject"].strip(),
                    item["message"].strip(),
                    1 if item.get("is_confidential", True) else 0,
                    item.get("status", "open"),
                    item.get("created_at", _now_iso()),
                ),
            )
        return item

    def get_employee_feedback(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if user_id:
            rows = self._conn.execute(
                """
                SELECT f.*, u.full_name AS user_name, u.email AS user_email
                FROM employee_feedback f
                LEFT JOIN users u ON u.id = f.user_id
                WHERE f.user_id = ?
                ORDER BY f.rowid DESC
                """,
                (user_id,),
            ).fetchall()
        else:
            rows = self._conn.execute(
                """
                SELECT f.*, u.full_name AS user_name, u.email AS user_email
                FROM employee_feedback f
                LEFT JOIN users u ON u.id = f.user_id
                ORDER BY f.rowid DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]

    # ---- meta ----
    def _set_meta_conn(self, key: str, value: Any):
        self._conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
            (key, json.dumps(value)),
        )

    def get_meta(self, key: str, default: Any = None) -> Any:
        r = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return json.loads(r["value"]) if r else default

    def set_meta(self, key: str, value: Any):
        with self._conn:
            self._set_meta_conn(key, value)

    def next_id(self, prefix: str) -> str:
        seq = self.get_meta("seq", {"e": 0, "pr": 0, "t": 0, "d": 0, "p": 0, "m": 0, "u": 0, "s": 0, "a": 0, "fb": 0})
        seq[prefix] = seq.get(prefix, 0) + 1
        self.set_meta("seq", seq)
        return f"{prefix}{seq[prefix]}"

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
