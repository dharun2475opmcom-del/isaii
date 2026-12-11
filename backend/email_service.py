"""Email notification service for WorkBalance.

Uses Resend's HTTPS API when RESEND_API_KEY is configured. SMTP remains as
a fallback for deployments that can reach an SMTP server.
"""
from email.message import EmailMessage
import os
import smtplib

import httpx

try:
    from dotenv import dotenv_values, load_dotenv
except ImportError:
    dotenv_values = None
    load_dotenv = None

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
RESEND_API_URL = "https://api.resend.com/emails"


def _sync_env():
    if os.getenv("WORKBALANCE_DISABLE_DOTENV") == "1":
        return
    if load_dotenv and os.path.exists(ENV_PATH):
        load_dotenv(ENV_PATH, override=True)


def configured() -> bool:
    _sync_env()
    resend_ready = bool(os.getenv("RESEND_API_KEY", "").strip())
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    smtp_ready = bool(smtp_host) and not smtp_host.lower().startswith("your")
    return resend_ready or smtp_ready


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
    for key, value in updates.items():
        os.environ[key] = value

    if os.getenv("WORKBALANCE_DISABLE_DOTENV") != "1":
        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(f"{key}={value}" for key, value in existing.items()) + "\n")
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
    lines.extend([
        f"  Task:             {task['name']}",
        f"  Required Skill:   {task['skill']}",
        f"  Estimated Effort: {task['hours']}h",
        f"  Deadline:         {task['deadline_days']} day(s)",
        f"  Priority:         {task['priority']}",
    ])
    if reason:
        lines.append(f"  Reason:           {reason}")
    lines.extend(["", "Please review this task in your WorkBalance workspace.", "", "— WorkBalance AI Agent"])
    return subject, "\n".join(lines)


def compose_employee_credentials_email(employee: dict, email: str, temporary_password: str):
    subject = "[WorkBalance] Your employee account is ready"
    body = "\n".join([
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
    ])
    return subject, body


def _send_with_resend(recipient: str, subject: str, body: str) -> dict:
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("RESEND_FROM_EMAIL", "").strip()
    if not sender:
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "failed", "provider": "resend",
            "error": "RESEND_FROM_EMAIL is missing. Configure a verified sender address in Render.",
        }

    try:
        response = httpx.post(
            RESEND_API_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"from": sender, "to": [recipient], "subject": subject, "text": body},
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "sent", "provider": "resend", "error": "",
            "provider_message_id": data.get("id", ""),
        }
    except httpx.HTTPStatusError as ex:
        try:
            detail = ex.response.json()
        except ValueError:
            detail = ex.response.text[:500]
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "failed", "provider": "resend",
            "error": f"Resend API returned HTTP {ex.response.status_code}: {detail}",
        }
    except Exception as ex:
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "failed", "provider": "resend",
            "error": f"{type(ex).__name__}: {ex}",
        }


def send_email_message(recipient: str, subject: str, body: str) -> dict:
    recipient = (recipient or "").strip()
    if not recipient:
        return {
            "recipient_email": "", "subject": subject, "body": body,
            "status": "skipped", "provider": "outbox",
            "error": "No email address registered for this employee.",
        }

    _sync_env()
    resend_key = os.getenv("RESEND_API_KEY", "").strip()
    if resend_key:
        return _send_with_resend(recipient, subject, body)

    if not configured():
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "simulated", "provider": "outbox", "error": "",
        }

    info = get_smtp_info()
    host, port, user = info["host"], info["port"], info["user"]
    password = os.getenv("SMTP_PASS", "").strip()
    sender = info["from_email"] or user or "noreply@workbalance.io"
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, recipient, subject
    msg.set_content(body)

    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15) as server:
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                if info["use_tls"]:
                    server.starttls()
                if user and password:
                    server.login(user, password)
                server.send_message(msg)
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "sent", "provider": "smtp", "error": "",
        }
    except Exception as ex:
        return {
            "recipient_email": recipient, "subject": subject, "body": body,
            "status": "failed", "provider": "smtp",
            "error": f"{type(ex).__name__}: {ex}",
        }


def send_task_assignment_email(employee: dict, task: dict, reason: str = "", assigned_by: str = "WorkBalance AI Agent") -> dict:
    recipient = (employee.get("email") or "").strip()
    subject, body = compose_task_assignment_email(employee, task, reason=reason, assigned_by=assigned_by)
    return send_email_message(recipient, subject, body)


def send_employee_credentials_email(employee: dict, email: str, temporary_password: str) -> dict:
    subject, body = compose_employee_credentials_email(employee, email, temporary_password)
    return send_email_message(email, subject, body)
