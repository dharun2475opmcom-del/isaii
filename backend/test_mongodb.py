from datetime import datetime
import os
import tempfile
import uuid

import mongomock

import auth
from database import Database
from migrate_sqlite_to_mongodb import migrate_sqlite_to_mongodb
from sqlite_legacy import Database as SQLiteDatabase


def test_mongodb_database_round_trips_records_and_atomic_ids():
    client = mongomock.MongoClient()
    db = Database(f"round_trip_{uuid.uuid4().hex}", client=client)
    try:
        employee = db.insert_employee(
            {
                "id": "e1",
                "name": "Test Employee",
                "email": "TEST@example.test",
                "skills": ["Python"],
                "capacity": 40,
            }
        )
        assert employee["email"] == "test@example.test"
        assert employee["skills"] == ["Python"]

        user = db.insert_user(
            {
                "id": "u1",
                "full_name": "Test Employee",
                "email": "TEST@example.test",
                "password_hash": auth.hash_password("Example@Password1"),
                "role": "employee",
                "employee_id": "e1",
                "is_active": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
            }
        )
        assert "password_hash" not in user
        assert db.get_user_by_email("test@EXAMPLE.test", include_hash=True)["id"] == "u1"

        assert [db.next_id("e"), db.next_id("e"), db.next_id("u")] == ["e1", "e2", "u1"]
        db.update_user("u1", {"must_change_password": True})
        assert db.get_user("u1")["must_change_password"] is True
        assert db.get_user("u1", include_hash=True)["password_hash"]
    finally:
        db.close()


def test_sqlite_migration_preserves_records_and_is_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        sqlite_path = os.path.join(tmp, "legacy_workbalance.db")
        source = SQLiteDatabase(sqlite_path)
        source.insert_employee(
            {
                "id": "e-custom",
                "name": "Custom Employee",
                "email": "CUSTOM@example.test",
                "skills": ["Python", "SQL"],
                "capacity": 40,
            }
        )
        project = source.insert_project(
            {"id": "pr-custom", "name": "Custom Project", "status": "active"}
        )
        source.insert_task(
            {
                "id": "t-custom",
                "project_id": project["id"],
                "name": "Custom Task",
                "skill": "Python",
                "hours": 4,
                "assignee": "e-custom",
                "deadline_days": 3,
            }
        )
        source.insert_user(
            {
                "id": "u-custom",
                "full_name": "Custom Employee",
                "email": "CUSTOM@example.test",
                "password_hash": auth.hash_password("Example@Password1"),
                "role": "employee",
                "employee_id": "e-custom",
                "is_active": True,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
            }
        )
        source.set_meta("seq", {"e": 1, "pr": 1, "t": 1})
        source.close()

        mongo = Database(f"migration_{uuid.uuid4().hex}", client=mongomock.MongoClient())
        try:
            first_counts = migrate_sqlite_to_mongodb(sqlite_path, mongo)
            second_counts = migrate_sqlite_to_mongodb(sqlite_path, mongo)
            assert first_counts == second_counts
            assert first_counts["employees"] == 1
            assert first_counts["tasks"] == 1
            assert mongo.get_employee_by_email("custom@example.test")["id"] == "e-custom"
            assert mongo.get_task("t-custom")["project_id"] == "pr-custom"
            imported_user = mongo.get_user_by_email("custom@example.test", include_hash=True)
            assert imported_user["employee_id"] == "e-custom"
            assert imported_user["password_hash"]
            assert mongo.next_id("e") == "e2"
            assert os.path.isfile(sqlite_path)
        finally:
            mongo.close()


def test_sqlite_migration_refuses_nonempty_mongodb_target():
    mongo = Database(f"nonempty_{uuid.uuid4().hex}", client=mongomock.MongoClient())
    with tempfile.TemporaryDirectory() as tmp:
        sqlite_path = os.path.join(tmp, "empty.db")
        SQLiteDatabase(sqlite_path).close()
        mongo.insert_employee({"id": "existing", "name": "Existing", "capacity": 40})
        try:
            try:
                migrate_sqlite_to_mongodb(sqlite_path, mongo)
                raise AssertionError("Migration must not overwrite existing MongoDB data.")
            except RuntimeError as error:
                assert "not empty" in str(error)
        finally:
            mongo.close()
