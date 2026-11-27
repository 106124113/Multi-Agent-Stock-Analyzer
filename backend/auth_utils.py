"""Authentication utilities: Google ID token verification and SMTP email OTP delivery."""

import logging
import os
import secrets
import smtplib
from email.message import EmailMessage
from typing import Any, Dict

import httpx
from fastapi import HTTPException

logger = logging.getLogger("equiagentic.auth")


def get_google_client_id() -> str:
    return (os.environ.get("GOOGLE_CLIENT_ID") or "").strip()


async def verify_google_id_token(credential: str) -> Dict[str, Any]:
    """Verify a Google Sign-In ID token (JWT) against Google's tokeninfo endpoint.

    Validates signature, expiration, audience (GOOGLE_CLIENT_ID), issuer, and email_verified.
    """
    client_id = get_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=503,
            detail="Google Sign-In is not configured on the server (missing GOOGLE_CLIENT_ID in backend/.env)."
        )

    token = (credential or "").strip()
    if not token or "." not in token:
        raise HTTPException(status_code=401, detail="Invalid or missing Google credential token.")

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                "https://oauth2.googleapis.com/tokeninfo",
                params={"id_token": token}
            )
    except httpx.HTTPError as err:
        logger.warning(f"Google token verification network error: {err}")
        raise HTTPException(
            status_code=503,
            detail="Unable to reach Google authentication servers to verify credential."
        )

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Google credential verification failed or token expired.")

    payload = resp.json()
    aud = payload.get("aud")
    iss = payload.get("iss")
    email_verified = str(payload.get("email_verified", "")).lower() == "true"
    email = (payload.get("email") or "").strip().lower()

    if aud != client_id:
        logger.warning(f"Google token audience mismatch: got {aud}")
        raise HTTPException(status_code=401, detail="Google token was not issued for this application.")

    if iss not in ("accounts.google.com", "https://accounts.google.com"):
        raise HTTPException(status_code=401, detail="Invalid Google token issuer.")

    if not email_verified or not email:
        raise HTTPException(status_code=401, detail="Google account email is not verified.")

    return {
        "email": email,
        "name": (payload.get("name") or email.split("@")[0]).strip(),
        "picture": payload.get("picture"),
    }


def generate_otp_code() -> str:
    """Generate a cryptographically random 6-digit verification code."""
    return f"{secrets.randbelow(1_000_000):06d}"


def send_verification_email(to_email: str, name: str, code: str) -> None:
    """Send a 6-digit email verification code via configured SMTP server."""
    smtp_host = (os.environ.get("SMTP_HOST") or "smtp.gmail.com").strip()
    smtp_port = int((os.environ.get("SMTP_PORT") or "587").strip())
    smtp_user = (os.environ.get("SMTP_USER") or "").strip()
    smtp_password = (os.environ.get("SMTP_PASSWORD") or "").strip()
    smtp_from = (os.environ.get("SMTP_FROM") or smtp_user).strip()

    if not smtp_user or not smtp_password or "your-" in smtp_user.lower():
        raise HTTPException(
            status_code=503,
            detail="Email verification service is not configured (set SMTP_USER and SMTP_PASSWORD in backend/.env)."
        )

    msg = EmailMessage()
    msg["Subject"] = f"EquiAgentic Verification Code: {code}"
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(
        f"Hello {name},\n\n"
        f"Your EquiAgentic email verification code is: {code}\n\n"
        f"This code expires in 10 minutes. If you did not create an account, you can ignore this email.\n"
    )

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
    except Exception as err:
        logger.error(f"Failed to send verification email to {to_email}: {err}")
        raise HTTPException(
            status_code=502,
            detail="Failed to send verification email. Please check SMTP credentials and try again."
        )
