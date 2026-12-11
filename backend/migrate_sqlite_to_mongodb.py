"""Copy an existing WorkBalance SQLite database into an empty MongoDB database."""
import argparse
import json
import os
import sqlite3
from typing import Dict, Iterable, Tuple

from database import DEFAULT_DB_NAME, Database

DEFAULT_SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workbalance.db")

_COLLECTIONS = (
    "employees",
    "projects",
    "tasks",
    "decisions",
    "emails",
    "meta",
    "users",
    "user_sessions",
    "audit_logs",
    "project_managers",
    "employee_feedback",
)

_JSON_FIELDS = {
    "employees": {"skills_json": "skills"},
    "decisions": {
        "moves_json": "moves",
        "before_json": "before",
        "projected_json": "projected",
        "actual_json": "actual",
    },
}

_BOOLEAN_FIELDS = {
    "users": ("is_active", "must_change_password"),
    "employee_feedback": ("is_confidential",),
}


def _sqlite_rows(connection: sqlite3.Connection, collection: str) -> Iterable[dict]:
    tables = {
        row[0]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    if collection not in tables:
        return []
    connection.row_factory = sqlite3.Row
    return [dict(row) for row in connection.execute(f'SELECT * FROM "{collection}"').fetchall()]


def _convert_row(collection: str, row: dict) -> Tuple[str, dict]:
    doc = dict(row)
    if collection == "meta":
        record_id = doc.pop("key")
        doc["value"] = json.loads(doc.pop("value"))
    elif collection == "project_managers":
        record_id = f"{doc['project_id']}:{doc['user_id']}"
    else:
        record_id = doc.pop("id")

    for source, target in _JSON_FIELDS.get(collection, {}).items():
        value = doc.pop(source, None)
        doc[target] = json.loads(value) if value else None if source == "projected_json" else []

    for key in _BOOLEAN_FIELDS.get(collection, ()):
        if key in doc:
            doc[key] = bool(doc[key])

    if collection == "users":
        doc["email"] = doc["email"].strip().lower()
        doc["email_key"] = doc["email"]
        doc["is_active"] = bool(doc.get("is_active", True))
        doc["must_change_password"] = bool(doc.get("must_change_password", False))
        if not doc.get("employee_code"):
            doc.pop("employee_code", None)
    elif collection == "employees":
        doc["email"] = (doc.get("email") or "").strip().lower()

    doc["_id"] = record_id
    if collection not in {"meta", "project_managers"}:
        doc["id"] = record_id
    return record_id, doc


def migrate_sqlite_to_mongodb(sqlite_path: str, database: Database) -> Dict[str, int]:
    source_path = os.path.abspath(sqlite_path)
    if not os.path.isfile(source_path):
        raise FileNotFoundError(f"SQLite source database does not exist: {source_path}")

    state_collection = database._collection("migration_state")
    marker = state_collection.find_one({"_id": "sqlite_to_mongodb"})
    if marker and marker.get("source_path") == source_path and marker.get("status") == "complete":
        return marker.get("counts", {})

    target_data_collections = (*_COLLECTIONS, "migration_state")
    has_target_data = any(
        database._collection(name).count_documents({}) > 0
        for name in target_data_collections
        if name != "migration_state"
    )
    if has_target_data and not (
        marker and marker.get("source_path") == source_path and marker.get("status") == "in_progress"
    ):
        raise RuntimeError(
            "The MongoDB target is not empty. Refusing to overwrite existing records."
        )

    state_collection.replace_one(
        {"_id": "sqlite_to_mongodb"},
        {"_id": "sqlite_to_mongodb", "source_path": source_path, "status": "in_progress"},
        upsert=True,
    )
    counts: Dict[str, int] = {}
    connection = sqlite3.connect(source_path)
    try:
        for collection in _COLLECTIONS:
            rows = _sqlite_rows(connection, collection)
            mongo_collection = database._collection(collection)
            for row in rows:
                record_id, doc = _convert_row(collection, row)
                mongo_collection.replace_one({"_id": record_id}, doc, upsert=True)
            counts[collection] = len(rows)
    finally:
        connection.close()

    state_collection.update_one(
        {"_id": "sqlite_to_mongodb"},
        {"$set": {"status": "complete", "counts": counts}},
    )
    return counts


def main():
    parser = argparse.ArgumentParser(
        description="Migrate WorkBalance records from SQLite to MongoDB without deleting the SQLite source."
    )
    parser.add_argument("--sqlite", default=DEFAULT_SQLITE_PATH, help="Existing SQLite database file")
    parser.add_argument("--database", default=DEFAULT_DB_NAME, help="MongoDB database name")
    args = parser.parse_args()

    database = Database(database_name=args.database)
    try:
        counts = migrate_sqlite_to_mongodb(args.sqlite, database)
    finally:
        database.close()

    print(f"SQLite data copied to MongoDB database '{args.database}'.")
    for collection, count in counts.items():
        print(f"  {collection}: {count}")
    print("The SQLite source file was left unchanged.")


if __name__ == "__main__":
    main()
