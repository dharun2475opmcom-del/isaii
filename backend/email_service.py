"""Email notification service for WorkBalance.
Sends real emails via SMTP when configured in backend/.env (or environment),
or logs them to the local SQLite outbox ('simulated') when SMTP is not configured."""
from email.message import EmailMessage
import os
import smtplib

try:
    from dotenv import dotenv_values, load_dotenv
except ImportError:
    dotenv_values = None
    load_dotenv = None

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def _sync_env():
    if os.getenv("WORKBALANCE_DISABLE_DOTENV") == "1":
        return
    if load_dotenv and os.path.exists(ENV_PATH):
        load_dotenv(ENV_PATH, override=True)


def configured() -> bool:
    _sync_env()
    host = os.getenv("SMTP_HOST", "").strip()
    return bool(host) and not host.lower().startswith("your")


def get_smtp_info() -> dict:
    _sync_env()
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587") or 587)
    user = os.getenv("SMTP_USER", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip() or user
    use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() not in ("0", "false", "no")
    return {
        "configured": configured(),
        "host": host,
        "port": port,
        "user": user,
        "from_email": sender,
        "use_tls": use_tls,
    }


def save_smtp_settings(
    host: str,
    port: int = 587,
    user: str = "",
    password: str = "",
    from_email: str = "",
    use_tls: bool = True,
) -> dict:
    existing = {}
    if dotenv_values and os.path.exists(ENV_PATH):
        existing = {k: v for k, v in dotenv_values(ENV_PATH).items() if v is not None}

    effective_pass = password if password else existing.get("SMTP_PASS", os.getenv("SMTP_PASS", ""))
    effective_from = from_email.strip() or user.strip()

    updates = {
        "SMTP_HOST": host.strip(),
        "SMTP_PORT": str(int(port)),
        "SMTP_USER": user.strip(),
        "SMTP_PASS": effective_pass,
        "SMTP_FROM": effective_from,
        "SMTP_USE_TLS": "true" if use_tls else "false",
    }
    existing.update(updates)
    for k, v in updates.items():
        os.environ[k] = v

    if os.getenv("WORKBALANCE_DISABLE_DOTENV") != "1":
        lines = [f"{k}={v}" for k, v in existing.items()]
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    return get_smtp_info()


def compose_task_assignment_email(employee: dict, task: dict, reason: str = "", assigned_by: str = "WorkBalance AI Agent"):
    subject = f"[WorkBalance] New Task Assigned: {task['name']} ({task['priority']} Priority)"
    lines = [
        f"Hi {employee['name']},",
        "",
        f"{assigned_by} has assigned a task to you in WorkBalance:",
        "",
    ]
    if task.get("project_name"):
        lines.append(f"  Project:          {task['project_name']}")
    lines.extend(
        [
            f"  Task:             {task['name']}",
            f"  Required Skill:   {task['skill']}",
            f"  Estimated Effort: {task['hours']}h",
            f"  Deadline:         {task['deadline_days']} day(s)",
            f"  Priority:         {task['priority']}",
        ]
    )
    if reason:
        lines.append(f"  Reason:           {reason}")
    lines.extend(
        [
            "",
            "Please review this task in your WorkBalance workspace.",
            "",
            "— WorkBalance AI Agent",
        ]
    )
    return subject, "\n".join(lines)


def compose_employee_credentials_email(employee: dict, email: str, temporary_password: str):
    subject = "[WorkBalance] Your employee account is ready"
    body = "\n".join(
        [
            f"Hi {employee['name']},",
            "",
            "Your WorkBalance employee account has been created.",
            "",
            f"Email: {email}",
            f"Temporary password: {temporary_password}",
            "",
            "Sign in to WorkBalance with these credentials. You will be asked to set a new password at your first sign-in.",
            "",
            "— WorkBalance",
        ]
    )
    return subject, body


def send_email_message(recipient: str, subject: str, body: str) -> dict:
    recipient = (recipient or "").strip()
    if not recipient:
        return {
            "recipient_email": "",
            "subject": subject,
            "body": body,
            "status": "skipped",
            "provider": "outbox",
            "error": "No email address registered for this employee.",
        }

    if not configured():
        return {
            "recipient_email": recipient,
            "subject": subject,
            "body": body,
            "status": "simulated",
            "provider": "outbox",
            "error": "",
        }

    info = get_smtp_info()
    host = info["host"]
    port = info["port"]
    user = info["user"]
    password = os.getenv("SMTP_PASS", "").strip()
    sender = info["from_email"] or user or "noreply@workbalance.io"
    use_tls = info["use_tls"]

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                if use_tls:
                    server.starttls()
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
        return {
            "recipient_email": recipient,
            "subject": subject,
            "body": body,
            "status": "sent",
            "provider": "smtp",
            "error": "",
        }
    except Exception as ex:
        return {
            "recipient_email": recipient,
            "subject": subject,
            "body": body,
            "status": "failed",
            "provider": "smtp",
            "error": f"{type(ex).__name__}: {ex}",
        }


def send_task_assignment_email(employee: dict, task: dict, reason: str = "", assigned_by: str = "WorkBalance AI Agent") -> dict:
    recipient = (employee.get("email") or "").strip()
    subject, body = compose_task_assignment_email(employee, task, reason=reason, assigned_by=assigned_by)
    return send_email_message(recipient, subject, body)


def send_employee_credentials_email(employee: dict, email: str, temporary_password: str) -> dict:
    subject, body = compose_employee_credentials_email(employee, email, temporary_password)
    return send_email_message(email, subject, body)
