"""CLI utility to securely create or promote the first Admin account in WorkBalance."""
import argparse
from datetime import datetime
import getpass
import sys

import auth
from database import DEFAULT_DB_NAME, Database


def create_admin_account(
    full_name: str,
    email: str,
    password: str,
    department: str = "Administration",
    job_title: str = "System Administrator",
    database_name: str = DEFAULT_DB_NAME,
) -> dict:
    ok, msg = auth.check_password_strength(password)
    if not ok:
        raise ValueError(msg)

    db = Database(database_name)
    try:
        existing = db.get_user_by_email(email)
        if existing:
            raise ValueError(f"A user with email '{email}' already exists (id={existing['id']}, role={existing['role']}).")
        now = datetime.now().isoformat(timespec="seconds")
        user = db.insert_user(
            {
                "id": db.next_id("u"),
                "full_name": full_name.strip(),
                "email": email.strip().lower(),
                "password_hash": auth.hash_password(password),
                "role": "admin",
                "department": department.strip(),
                "job_title": job_title.strip(),
                "employee_code": None,
                "employee_id": None,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
                "last_login_at": None,
            }
        )
        auth.record_audit(
            db,
            actor_user_id=user["id"],
            action="bootstrap_admin_created",
            target_type="user",
            target_id=user["id"],
            details=f"Initial admin account created via CLI for {user['email']}",
        )
        return user
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Create the initial WorkBalance Admin account.")
    parser.add_argument("--name", help="Full name of the administrator")
    parser.add_argument("--email", help="Administrator login email")
    parser.add_argument("--department", default="Administration")
    parser.add_argument("--title", default="System Administrator")
    parser.add_argument("--database", default=DEFAULT_DB_NAME, help="MongoDB database name")
    args = parser.parse_args()

    full_name = args.name or input("Admin full name: ").strip()
    email = args.email or input("Admin email: ").strip()
    password = getpass.getpass("Admin password (min 8 chars, upper, lower, digit, special): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Error: Passwords do not match.", file=sys.stderr)
        sys.exit(1)

    try:
        user = create_admin_account(
            full_name=full_name,
            email=email,
            password=password,
            department=args.department,
            job_title=args.title,
            database_name=args.database,
        )
        print(f"Created Admin account: {user['full_name']} <{user['email']}> (id={user['id']})")
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
