"""Authentication, password hashing (Argon2id), JWT tokens, refresh sessions,
CSRF helpers, brute-force rate limiting, and audit logging for WorkBalance."""
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hashlib
import os
import secrets
import string
from typing import Any, Dict, Optional, Tuple

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Response
import jwt

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=False)
except ImportError:
    pass

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15") or 15)
REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7") or 7)
REFRESH_COOKIE_NAME = "wb_refresh_token"
CSRF_COOKIE_NAME = "wb_csrf_token"
CSRF_HEADER_NAME = "x-csrf-token"

_EPHEMERAL_SECRET = secrets.token_urlsafe(48)
_PASSWORD_HASHER = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def get_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret and not env_secret.startswith("change-me"):
        return env_secret
    return _EPHEMERAL_SECRET


def cookie_secure() -> bool:
    return os.getenv("COOKIE_SECURE", "false").strip().lower() in ("1", "true", "yes")


def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against an Argon2id hash."""
    if not password or not hashed:
        return False
    try:
        return _PASSWORD_HASHER.verify(hashed, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def check_password_strength(password: str) -> Tuple[bool, str]:
    """Enforce strong password rules: min 8 chars, upper, lower, digit, special."""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one digit."
    if not any(not c.isalnum() for c in password):
        return False, "Password must contain at least one special character."
    return True, ""


def generate_temporary_password(length: int = 20) -> str:
    """Generate a high-entropy password that satisfies the configured strength rules."""
    if length < 8:
        raise ValueError("Temporary passwords must be at least 8 characters long.")
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    password_chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice("!@#$%^&*()-_=+"),
    ]
    password_chars.extend(secrets.choice(alphabet) for _ in range(length - len(password_chars)))
    secrets.SystemRandom().shuffle(password_chars)
    return "".join(password_chars)


def create_access_token(
    user_id: str,
    role: str,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    delta = expires_delta if expires_delta is not None else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "jti": secrets.token_urlsafe(12),
        "iat": int(now.timestamp()),
        "exp": int((now + delta).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        payload = jwt.decode(token, get_jwt_secret(), algorithms=[ALGORITHM])
        if payload.get("type") != "access" or not payload.get("sub"):
            return None
        return payload
    except jwt.PyJWTError:
        return None


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def refresh_expiry_iso() -> str:
    return (datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)).isoformat()


def is_expired_iso(iso_ts: str) -> bool:
    try:
        dt = datetime.fromisoformat(iso_ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= dt
    except ValueError:
        return True


def set_auth_cookies(response: Response, refresh_token: str, csrf_token: str):
    max_age = REFRESH_TOKEN_EXPIRE_DAYS * 86400
    is_secure = cookie_secure()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/api/auth",
        max_age=max_age,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=is_secure,
        samesite="lax",
        path="/",
        max_age=max_age,
    )


def clear_auth_cookies(response: Response):
    is_secure = cookie_secure()
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/api/auth", httponly=True, secure=is_secure, samesite="lax")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", httponly=False, secure=is_secure, samesite="lax")


def record_audit(db, actor_user_id: Optional[str], action: str, target_type: str = "", target_id: str = "", details: str = ""):
    db.insert_audit_log(
        {
            "id": db.next_id("a"),
            "actor_user_id": actor_user_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "details": details,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
    )


class LoginRateLimiter:
    """Sliding-window brute-force rate limiter keyed by (ip, email)."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 300, lock_seconds: int = 300):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.lock_seconds = lock_seconds
        self._failures: Dict[str, deque] = defaultdict(deque)
        self._locked_until: Dict[str, float] = {}

    def _key(self, ip: str, email: str) -> str:
        return f"{ip or 'unknown'}::{(email or '').strip().lower()}"

    def check(self, ip: str, email: str) -> Optional[int]:
        now = datetime.now(timezone.utc).timestamp()
        k = self._key(ip, email)
        until = self._locked_until.get(k)
        if until and now < until:
            return max(1, int(until - now))
        if until and now >= until:
            self._locked_until.pop(k, None)
        return None

    def record_failure(self, ip: str, email: str):
        now = datetime.now(timezone.utc).timestamp()
        k = self._key(ip, email)
        q = self._failures[k]
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        q.append(now)
        if len(q) >= self.max_attempts:
            self._locked_until[k] = now + self.lock_seconds
            q.clear()

    def record_success(self, ip: str, email: str):
        k = self._key(ip, email)
        self._failures.pop(k, None)
        self._locked_until.pop(k, None)

    def reset(self):
        self._failures.clear()
        self._locked_until.clear()


login_rate_limiter = LoginRateLimiter()
