"""Authentication, Gmail-only validation, and email OTP verification."""

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import base64
from typing import Any

from database.db_manager import DatabaseManager, utc_now_iso


GMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@gmail\.com$", re.IGNORECASE)
_PROCESS_SECRET = secrets.token_hex(32)


class AuthError(Exception):
    """Base authentication error with HTTP status code."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _get_auth_secret() -> str:
    return os.getenv("AUTH_SECRET") or os.getenv("GEMINI_API_KEY") or _PROCESS_SECRET


def validate_gmail(email: str) -> str:
    """Ensure the email is a valid @gmail.com address and return it normalized."""
    cleaned = email.strip().lower()
    if not GMAIL_REGEX.match(cleaned):
        raise AuthError("Only @gmail.com Google accounts are allowed.", status_code=400)
    return cleaned


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random salt."""
    if len(password) < 6:
        raise AuthError("Password must be at least 6 characters.", status_code=400)
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2 hash."""
    try:
        salt, expected_hex = stored_hash.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return hmac.compare_digest(dk.hex(), expected_hex)


def create_session_token(email: str, ttl_hours: int = 72) -> str:
    """Create an HMAC-signed session token."""
    exp = int((datetime.now(timezone.utc) + timedelta(hours=ttl_hours)).timestamp())
    payload = json.dumps({"email": email, "exp": exp}, separators=(",", ":")).encode("utf-8")
    b64_payload = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(
        _get_auth_secret().encode("utf-8"),
        b64_payload.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{b64_payload}.{sig}"


def verify_session_token(token: str) -> dict[str, Any]:
    """Verify an HMAC-signed session token and return its payload."""
    try:
        b64_payload, sig = token.split(".", 1)
    except ValueError as exc:
        raise AuthError("Invalid session token.", status_code=401) from exc

    expected_sig = hmac.new(
        _get_auth_secret().encode("utf-8"),
        b64_payload.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise AuthError("Invalid session token.", status_code=401)

    padding = "=" * (-len(b64_payload) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(b64_payload + padding).decode("utf-8"))
    except Exception as exc:
        raise AuthError("Invalid session token.", status_code=401) from exc

    if int(payload.get("exp", 0)) < int(datetime.now(timezone.utc).timestamp()):
        raise AuthError("Session expired. Please sign in again.", status_code=401)
    return payload


def _hash_otp(email: str, otp: str) -> str:
    return hashlib.sha256(f"{email}:{otp}:{_get_auth_secret()}".encode("utf-8")).hexdigest()


def send_otp_email(to_email: str, otp: str) -> None:
    """Send a 6-digit OTP to the user's Gmail address via SMTP."""
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))

    if not smtp_user or not smtp_pass:
        raise AuthError(
            "Email OTP service is not configured. Set SMTP_USER and SMTP_PASS (Gmail App Password) in environment variables.",
            status_code=500,
        )

    msg = EmailMessage()
    msg["Subject"] = "Your Docana AI Verification Code"
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.set_content(
        f"Your Docana AI verification code is: {otp}\n\n"
        "This code expires in 10 minutes. If you did not request this, please ignore this email."
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.send_message(msg)
    except Exception as exc:
        raise AuthError(f"Failed to send OTP email: {exc}", status_code=500) from exc


def request_signup_otp(db: DatabaseManager, email: str) -> dict[str, str]:
    """Validate Gmail, ensure account doesn't exist, and email a 6-digit OTP."""
    clean_email = validate_gmail(email)
    with db._connection() as conn:
        existing = conn.execute("SELECT email FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing:
            raise AuthError("An account with this Gmail already exists. Please sign in.", status_code=409)

        otp = f"{secrets.randbelow(1_000_000):06d}"
        otp_hash = _hash_otp(clean_email, otp)
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat()

        conn.execute(
            """
            INSERT INTO email_otps (email, otp_hash, expires_at, attempts)
            VALUES (?, ?, ?, 0)
            ON CONFLICT(email) DO UPDATE SET
                otp_hash = excluded.otp_hash,
                expires_at = excluded.expires_at,
                attempts = 0
            """,
            (clean_email, otp_hash, expires_at),
        )

    send_otp_email(clean_email, otp)
    return {"message": f"OTP sent to {clean_email}", "email": clean_email}


def verify_signup_and_create_user(
    db: DatabaseManager, email: str, otp: str, password: str
) -> dict[str, Any]:
    """Verify OTP, create the user account, and return a session token."""
    clean_email = validate_gmail(email)
    clean_otp = otp.strip()
    pw_hash = hash_password(password)

    with db._connection() as conn:
        row = conn.execute(
            "SELECT otp_hash, expires_at, attempts FROM email_otps WHERE email = ?",
            (clean_email,),
        ).fetchone()
        if not row:
            raise AuthError("No OTP requested for this email. Please request a new code.", status_code=400)

        if row["attempts"] >= 5:
            raise AuthError("Too many failed OTP attempts. Please request a new code.", status_code=429)

        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            raise AuthError("OTP has expired. Please request a new code.", status_code=400)

        if not hmac.compare_digest(_hash_otp(clean_email, clean_otp), row["otp_hash"]):
            conn.execute(
                "UPDATE email_otps SET attempts = attempts + 1 WHERE email = ?",
                (clean_email,),
            )
            raise AuthError("Invalid OTP code.", status_code=400)

        existing = conn.execute("SELECT email FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing:
            raise AuthError("Account already exists. Please sign in.", status_code=409)

        conn.execute(
            "INSERT INTO users (email, password_hash, is_verified, created_at) VALUES (?, ?, 1, ?)",
            (clean_email, pw_hash, utc_now_iso()),
        )
        conn.execute("DELETE FROM email_otps WHERE email = ?", (clean_email,))

    token = create_session_token(clean_email)
    return {"token": token, "email": clean_email}


def login_user(db: DatabaseManager, email: str, password: str) -> dict[str, Any]:
    """Authenticate an existing Gmail user and return a session token."""
    clean_email = validate_gmail(email)
    with db._connection() as conn:
        row = conn.execute(
            "SELECT email, password_hash FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if not row or not verify_password(password, row["password_hash"]):
        raise AuthError("Invalid Gmail or password.", status_code=401)

    token = create_session_token(clean_email)
    return {"token": token, "email": clean_email}
