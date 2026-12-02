"""SQLite persistence layer for WorkBalance.
Stores employees (including admin-registered details & skills), tasks,
agent proposals/metadata, and decision + auto-assignment history."""
import json
import os
import sqlite3
from typing import Any, Dict, List, Optional

DEFAULT_DB_PATH = os.getenv(
    "WORKBALANCE_DB_PATH",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "workbalance.db"),
)


class Database:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        # Keep a persistent connection for :memory:, or open per-call / shared connection safely.
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        with self._conn:
            self._conn.executescript(
                """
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

                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    skill TEXT NOT NULL,
                    hours REAL NOT NULL,
                    assignee TEXT NOT NULL DEFAULT '',
                    deadline_days REAL NOT NULL,
                    priority TEXT NOT NULL DEFAULT 'Medium',
                    status TEXT NOT NULL DEFAULT 'open',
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
                """
            )

    def is_empty(self) -> bool:
        row = self._conn.execute("SELECT COUNT(*) AS cnt FROM employees").fetchone()
        has_meta = self._conn.execute("SELECT COUNT(*) AS cnt FROM meta WHERE key = 'seq'").fetchone()
        return row["cnt"] == 0 and has_meta["cnt"] == 0

    def reset_seed(self, employees: List[Dict[str, Any]], tasks: List[Dict[str, Any]], seq: Dict[str, int]):
        with self._conn:
            self._conn.execute("DELETE FROM employees")
            self._conn.execute("DELETE FROM tasks")
            self._conn.execute("DELETE FROM decisions")
            self._conn.execute("DELETE FROM emails")
            self._conn.execute("DELETE FROM meta")
            for e in employees:
                self._insert_employee_conn(e)
            for t in tasks:
                self._insert_task_conn(t)
            self._set_meta_conn("seq", seq)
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

    def _insert_task_conn(self, t: Dict[str, Any]):
        self._conn.execute(
            """
            INSERT INTO tasks (id, name, skill, hours, assignee, deadline_days, priority, status, actual_days, actual_hours)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                t["id"],
                t["name"],
                t["skill"],
                float(t["hours"]),
                t.get("assignee") or "",
                float(t["deadline_days"]),
                t.get("priority", "Medium"),
                t.get("status", "open"),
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

    def _row_to_task(self, r: sqlite3.Row) -> Dict[str, Any]:
        d = {
            "id": r["id"],
            "name": r["name"],
            "skill": r["skill"],
            "hours": r["hours"],
            "assignee": r["assignee"],
            "deadline_days": r["deadline_days"],
            "priority": r["priority"],
            "status": r["status"],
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

    # ---- employees ----
    def get_employees(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM employees ORDER BY rowid ASC").fetchall()
        return [self._row_to_employee(r) for r in rows]

    def get_employee(self, eid: str) -> Optional[Dict[str, Any]]:
        r = self._conn.execute("SELECT * FROM employees WHERE id = ?", (eid,)).fetchone()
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
                SET name = ?, skill = ?, hours = ?, assignee = ?, deadline_days = ?,
                    priority = ?, status = ?, actual_days = ?, actual_hours = ?
                WHERE id = ?
                """,
                (
                    merged["name"],
                    merged["skill"],
                    float(merged["hours"]),
                    merged.get("assignee") or "",
                    float(merged["deadline_days"]),
                    merged.get("priority", "Medium"),
                    merged.get("status", "open"),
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
        seq = self.get_meta("seq", {"e": 0, "t": 0, "d": 0, "p": 0})
        seq[prefix] = seq.get(prefix, 0) + 1
        self.set_meta("seq", seq)
        return f"{prefix}{seq[prefix]}"

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
