"""MongoDB persistence layer for WorkBalance."""
from datetime import datetime
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=False)

DEFAULT_MONGODB_URI = os.getenv("MONGODB_URI") or "mongodb://localhost:27017"
DEFAULT_DB_NAME = os.getenv("MONGODB_DATABASE", "workbalance")

_SEQUENCE_DEFAULTS = {
    "e": 0, "pr": 0, "t": 0, "d": 0, "p": 0, "m": 0,
    "u": 0, "s": 0, "a": 0, "fb": 0,
}
_MOCK_CLIENT = None


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Database:
    def __init__(
        self,
        database_name: Optional[str] = None,
        *,
        uri: Optional[str] = None,
        client=None,
    ):
        global _MOCK_CLIENT
        self.database_name = database_name or DEFAULT_DB_NAME
        self._owns_client = client is None
        if client is None and os.getenv("WORKBALANCE_MONGODB_MOCK") == "1":
            import mongomock

            if _MOCK_CLIENT is None:
                _MOCK_CLIENT = mongomock.MongoClient()
            client = _MOCK_CLIENT
            self._owns_client = False
        elif client is None:
            client = MongoClient(
                uri or DEFAULT_MONGODB_URI,
                serverSelectionTimeoutMS=int(os.getenv("MONGODB_TIMEOUT_MS", "5000")),
            )
        self.client = client
        self._db = client[self.database_name]
        self._init_indexes()

    def _init_indexes(self):
        self._db.users.create_index([("email_key", ASCENDING)], unique=True)
        self._db.users.create_index(
            [("employee_code", ASCENDING)],
            unique=True,
            sparse=True,
        )
        self._db.users.create_index([("role", ASCENDING)])
        self._db.user_sessions.create_index([("refresh_token_hash", ASCENDING)], unique=True)
        self._db.user_sessions.create_index([("user_id", ASCENDING)])
        self._db.audit_logs.create_index([("created_at", DESCENDING)])
        self._db.audit_logs.create_index([("actor_user_id", ASCENDING)])
        self._db.tasks.create_index([("project_id", ASCENDING)])
        self._db.tasks.create_index([("assignee", ASCENDING)])
        self._db.employees.create_index([("email", ASCENDING)])
        self._db.project_managers.create_index(
            [("project_id", ASCENDING), ("user_id", ASCENDING)],
            unique=True,
        )

    def _collection(self, name: str):
        return self._db[name]

    @staticmethod
    def _public(doc: Optional[dict]) -> Optional[dict]:
        if doc is None:
            return None
        return {key: value for key, value in doc.items() if key not in {"_id", "email_key"}}

    def _get(self, collection: str, record_id: str) -> Optional[dict]:
        return self._public(self._collection(collection).find_one({"_id": record_id}))

    def _insert(self, collection: str, item: Dict[str, Any]) -> dict:
        doc = dict(item)
        doc["_id"] = doc["id"]
        self._collection(collection).insert_one(doc)
        return self._get(collection, doc["_id"])

    def _replace(self, collection: str, record_id: str, item: Dict[str, Any]) -> Optional[dict]:
        doc = dict(item)
        doc["id"] = record_id
        doc["_id"] = record_id
        self._collection(collection).replace_one({"_id": record_id}, doc, upsert=True)
        return self._get(collection, record_id)

    def _all(self, collection: str, sort=None) -> List[dict]:
        cursor = self._collection(collection).find({})
        if sort:
            cursor = cursor.sort(sort)
        else:
            cursor = cursor.sort("_id", ASCENDING)
        return [self._public(doc) for doc in cursor]

    def is_empty(self) -> bool:
        return (
            self._collection("employees").count_documents({}) == 0
            and self._collection("meta").find_one({"_id": "seq"}) is None
        )

    def ping(self):
        return self.client.admin.command("ping")

    def reset_seed(
        self,
        employees: List[Dict[str, Any]],
        projects: List[Dict[str, Any]],
        tasks: List[Dict[str, Any]],
        seq: Dict[str, int],
    ):
        old_seq = self.get_meta("seq", {})
        merged_seq = {
            **seq,
            **{key: old_seq.get(key, seq.get(key, 0)) for key in _SEQUENCE_DEFAULTS},
        }
        for collection in ("project_managers", "decisions", "emails", "tasks", "projects", "employees", "meta"):
            self._collection(collection).delete_many({})
        self._collection("users").update_many({}, {"$set": {"employee_id": None}})

        for employee in employees:
            self.insert_employee(employee)
        for project in projects:
            self.insert_project(project)
        for task in tasks:
            self.insert_task(task)

        for employee in employees:
            email = (employee.get("email") or "").strip().lower()
            if email:
                self._collection("users").update_many(
                    {"email": email},
                    {"$set": {"employee_id": employee["id"]}},
                )
        self.set_meta("seq", merged_seq)
        self.set_meta("version", 0)
        self.set_meta("proposal", None)

    # ---- projects ----
    def get_projects(self) -> List[Dict[str, Any]]:
        return self._all("projects")

    def get_project(self, pid: str) -> Optional[Dict[str, Any]]:
        return self._get("projects", pid)

    def insert_project(self, project: Dict[str, Any]) -> Dict[str, Any]:
        doc = {
            "id": project["id"],
            "name": project["name"],
            "client": project.get("client", ""),
            "description": project.get("description", ""),
            "start_date": project.get("start_date", ""),
            "due_date": project.get("due_date", ""),
            "status": project.get("status", "active"),
            "created_at": project.get("created_at", _now_iso()),
        }
        return self._insert("projects", doc)

    def update_project(self, pid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_project(pid)
        if not existing:
            return None
        existing.update(fields)
        existing.pop("_id", None)
        return self._replace("projects", pid, existing)

    def delete_project(self, pid: str):
        self._collection("projects").delete_one({"_id": pid})
        self._collection("project_managers").delete_many({"project_id": pid})

    # ---- project manager assignments ----
    def set_manager_projects(self, user_id: str, project_ids: List[str]):
        collection = self._collection("project_managers")
        collection.delete_many({"user_id": user_id})
        now = _now_iso()
        for project_id in project_ids:
            collection.update_one(
                {"project_id": project_id, "user_id": user_id},
                {"$setOnInsert": {"assigned_at": now}},
                upsert=True,
            )

    def assign_project_manager(self, project_id: str, user_id: str):
        self._collection("project_managers").update_one(
            {"project_id": project_id, "user_id": user_id},
            {"$setOnInsert": {"assigned_at": _now_iso()}},
            upsert=True,
        )

    def get_manager_project_ids(self, user_id: str) -> List[str]:
        rows = self._collection("project_managers").find({"user_id": user_id}).sort("assigned_at", ASCENDING)
        return [row["project_id"] for row in rows]

    def get_project_manager_ids(self, project_id: str) -> List[str]:
        rows = self._collection("project_managers").find({"project_id": project_id})
        return [row["user_id"] for row in rows]

    # ---- employees ----
    def get_employees(self) -> List[Dict[str, Any]]:
        return self._all("employees")

    def get_employee(self, eid: str) -> Optional[Dict[str, Any]]:
        return self._get("employees", eid)

    def get_employee_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        if not email:
            return None
        return self._public(self._collection("employees").find_one({"email": email.strip().lower()}))

    def insert_employee(self, employee: Dict[str, Any]) -> Dict[str, Any]:
        doc = {
            "id": employee["id"],
            "name": employee["name"],
            "email": employee.get("email", "").strip().lower(),
            "role": employee.get("role", ""),
            "department": employee.get("department", ""),
            "experience": employee.get("experience", ""),
            "skills": list(employee.get("skills", [])),
            "capacity": float(employee["capacity"]),
            "other_hours": float(employee.get("other_hours", 0)),
            "joined_at": employee.get("joined_at", ""),
        }
        return self._insert("employees", doc)

    def update_employee(self, eid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_employee(eid)
        if not existing:
            return None
        existing.update(fields)
        if "email" in existing:
            existing["email"] = existing["email"].strip().lower()
        existing["skills"] = list(existing.get("skills", []))
        existing["capacity"] = float(existing["capacity"])
        existing["other_hours"] = float(existing.get("other_hours", 0))
        return self._replace("employees", eid, existing)

    def delete_employee(self, eid: str):
        self._collection("employees").delete_one({"_id": eid})
        self._collection("users").update_many({"employee_id": eid}, {"$set": {"employee_id": None}})

    # ---- tasks ----
    def get_tasks(self) -> List[Dict[str, Any]]:
        return self._all("tasks")

    def get_task(self, tid: str) -> Optional[Dict[str, Any]]:
        return self._get("tasks", tid)

    def insert_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        doc = {
            "id": task["id"],
            "project_id": task.get("project_id", ""),
            "name": task["name"],
            "skill": task["skill"],
            "hours": float(task["hours"]),
            "assignee": task.get("assignee") or "",
            "deadline_days": float(task["deadline_days"]),
            "priority": task.get("priority", "Medium"),
            "status": task.get("status", "open"),
            "progress": int(task.get("progress", 100 if task.get("status") == "done" else 0)),
            "notes": task.get("notes", ""),
            "actual_days": task.get("actual_days"),
            "actual_hours": task.get("actual_hours"),
        }
        return self._insert("tasks", doc)

    def update_task(self, tid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_task(tid)
        if not existing:
            return None
        existing.update(fields)
        existing["hours"] = float(existing["hours"])
        existing["deadline_days"] = float(existing["deadline_days"])
        existing["assignee"] = existing.get("assignee") or ""
        existing["progress"] = int(existing.get("progress", 0))
        return self._replace("tasks", tid, existing)

    def set_task_assignees(self, assignments: Dict[str, str]):
        collection = self._collection("tasks")
        for task_id, employee_id in assignments.items():
            collection.update_one({"_id": task_id}, {"$set": {"assignee": employee_id or ""}})

    def delete_task(self, tid: str):
        self._collection("tasks").delete_one({"_id": tid})

    # ---- decisions / history ----
    def get_history(self) -> List[Dict[str, Any]]:
        return self._all("decisions", [("decided_at", ASCENDING), ("_id", ASCENDING)])

    def insert_decision(self, record: Dict[str, Any]):
        doc = dict(record)
        doc["moves"] = list(record.get("moves", []))
        return self._insert("decisions", doc)

    # ---- emails ----
    def insert_email(self, mail: Dict[str, Any]) -> Dict[str, Any]:
        doc = {
            **mail,
            "recipient_email": mail.get("recipient_email", ""),
            "error": mail.get("error", ""),
        }
        return self._insert("emails", doc)

    def get_emails(self) -> List[Dict[str, Any]]:
        return self._all("emails", [("sent_at", DESCENDING), ("_id", DESCENDING)])

    def get_email(self, mid: str) -> Optional[Dict[str, Any]]:
        return self._get("emails", mid)

    def update_email_delivery(
        self, mid: str, recipient_email: str, status: str, provider: str, error: str, sent_at: str
    ):
        self._collection("emails").update_one(
            {"_id": mid},
            {"$set": {
                "recipient_email": recipient_email,
                "status": status,
                "provider": provider,
                "error": error,
                "sent_at": sent_at,
            }},
        )
        return self.get_email(mid)

    # ---- users (RBAC accounts) ----
    def get_users(self, role: Optional[str] = None, is_active: Optional[bool] = None) -> List[Dict[str, Any]]:
        query = {}
        if role:
            query["role"] = role
        if is_active is not None:
            query["is_active"] = bool(is_active)
        rows = self._collection("users").find(query).sort(
            [("created_at", DESCENDING), ("_id", DESCENDING)]
        )
        return [self._public(row) for row in rows]

    def get_user(self, uid: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        user = self._get("users", uid)
        if user and not include_hash:
            user.pop("password_hash", None)
        return user

    def get_user_by_email(self, email: str, include_hash: bool = False) -> Optional[Dict[str, Any]]:
        user = self._public(self._collection("users").find_one({"email_key": email.strip().lower()}))
        if user and not include_hash:
            user.pop("password_hash", None)
        return user

    def count_active_admins(self) -> int:
        return self._collection("users").count_documents({"role": "admin", "is_active": True})

    def insert_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        employee_code = (user.get("employee_code") or "").strip() or None
        doc = {
            **user,
            "full_name": user["full_name"].strip(),
            "email": user["email"].strip().lower(),
            "email_key": user["email"].strip().lower(),
            "department": user.get("department", "").strip(),
            "job_title": user.get("job_title", "").strip(),
            "employee_code": employee_code,
            "is_active": bool(user.get("is_active", True)),
            "must_change_password": bool(user.get("must_change_password", False)),
        }
        if employee_code is None:
            doc.pop("employee_code", None)
        self._insert("users", doc)
        return self.get_user(user["id"])

    def update_user(self, uid: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        existing = self.get_user(uid, include_hash=True)
        if not existing:
            return None
        existing.update(fields)
        existing["updated_at"] = fields.get("updated_at", _now_iso())
        existing["full_name"] = existing["full_name"].strip()
        existing["email"] = existing["email"].strip().lower()
        existing["email_key"] = existing["email"]
        existing["department"] = existing.get("department", "").strip()
        existing["job_title"] = existing.get("job_title", "").strip()
        existing["employee_code"] = (existing.get("employee_code") or "").strip() or None
        existing["is_active"] = bool(existing.get("is_active", True))
        existing["must_change_password"] = bool(existing.get("must_change_password", False))
        if existing["employee_code"] is None:
            existing.pop("employee_code", None)
        self._replace("users", uid, existing)
        return self.get_user(uid)

    # ---- user sessions ----
    def insert_session(self, session: Dict[str, Any]):
        return self._insert("user_sessions", session)

    def get_session_by_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        return self._public(self._collection("user_sessions").find_one({"refresh_token_hash": token_hash}))

    def revoke_session(self, session_id: str):
        self._collection("user_sessions").update_one(
            {"_id": session_id, "revoked_at": None},
            {"$set": {"revoked_at": _now_iso()}},
        )

    def revoke_user_sessions(self, user_id: str, except_session_id: Optional[str] = None):
        query = {"user_id": user_id, "revoked_at": None}
        if except_session_id:
            query["_id"] = {"$ne": except_session_id}
        self._collection("user_sessions").update_many(query, {"$set": {"revoked_at": _now_iso()}})

    # ---- audit logs ----
    def insert_audit_log(self, entry: Dict[str, Any]):
        return self._insert("audit_logs", {
            **entry,
            "target_type": entry.get("target_type", ""),
            "target_id": entry.get("target_id", ""),
            "details": entry.get("details", ""),
            "created_at": entry.get("created_at", _now_iso()),
        })

    def get_audit_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        logs = self._all("audit_logs", [("created_at", DESCENDING), ("_id", DESCENDING)])[:limit]
        for log in logs:
            actor = self.get_user(log.get("actor_user_id") or "")
            log["actor_name"] = actor.get("full_name") if actor else None
            log["actor_email"] = actor.get("email") if actor else None
            log["actor_role"] = actor.get("role") if actor else None
        return logs

    # ---- employee confidential feedback ----
    def insert_employee_feedback(self, item: Dict[str, Any]) -> Dict[str, Any]:
        doc = {
            **item,
            "category": item.get("category", "workload"),
            "subject": item["subject"].strip(),
            "message": item["message"].strip(),
            "is_confidential": bool(item.get("is_confidential", True)),
            "status": item.get("status", "open"),
            "created_at": item.get("created_at", _now_iso()),
        }
        return self._insert("employee_feedback", doc)

    def get_employee_feedback(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        query = {"user_id": user_id} if user_id else {}
        rows = self._collection("employee_feedback").find(query).sort(
            [("created_at", DESCENDING), ("_id", DESCENDING)]
        )
        feedback = [self._public(row) for row in rows]
        for item in feedback:
            user = self.get_user(item.get("user_id") or "")
            item["user_name"] = user.get("full_name") if user else None
            item["user_email"] = user.get("email") if user else None
        return feedback

    # ---- meta and counters ----
    def get_meta(self, key: str, default: Any = None) -> Any:
        item = self._collection("meta").find_one({"_id": key})
        return item.get("value", default) if item else default

    def set_meta(self, key: str, value: Any):
        self._collection("meta").replace_one({"_id": key}, {"_id": key, "value": value}, upsert=True)

    def next_id(self, prefix: str) -> str:
        if prefix not in _SEQUENCE_DEFAULTS:
            raise ValueError(f"Unknown ID sequence prefix: {prefix}")
        self._collection("meta").update_one(
            {"_id": "seq"},
            {"$setOnInsert": {"value": dict(_SEQUENCE_DEFAULTS)}},
            upsert=True,
        )
        sequence = self._collection("meta").find_one_and_update(
            {"_id": "seq"},
            {"$inc": {f"value.{prefix}": 1}},
            return_document=ReturnDocument.AFTER,
        )
        return f"{prefix}{sequence['value'][prefix]}"

    def close(self):
        if self._owns_client and self.client is not None:
            self.client.close()
            self.client = None
