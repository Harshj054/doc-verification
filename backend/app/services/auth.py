"""Officer sign-in.

Demo authentication: one hard-coded officer account, no roles, no user store.
Deliberately minimal — the tender's real requirements (RBAC, MFA, SSO against
government e-auth) are out of scope for the prototype and are listed as such.

Two things are still done properly, because getting them wrong would be worse
than having no login at all:

  - The password is checked on the server. A frontend-only check would sit in
    the JS bundle in plain text, readable by anyone who opens devtools.
  - Comparisons are constant-time.

Tokens are HMAC-signed with the stdlib — no extra dependency, and no illusion
that this is a JWT-grade session system.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from app.config import settings


class AuthError(Exception):
    pass


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: bytes) -> str:
    return _b64e(hmac.new(settings.session_secret.encode(), payload, hashlib.sha256).digest())


def verify_credentials(email: str, password: str) -> dict:
    """Returns the officer record, or raises AuthError."""
    email_ok = hmac.compare_digest(email.strip().lower(), settings.officer_email.lower())
    password_ok = hmac.compare_digest(password, settings.officer_password)

    # Evaluate both before branching so a wrong email and a wrong password take
    # the same path.
    if not (email_ok and password_ok):
        raise AuthError("credentials do not match an officer account")

    return {
        "email": settings.officer_email,
        "name": settings.officer_name,
        "designation": settings.officer_designation,
        # What lands in decided_by and the audit trail.
        "officer_id": settings.officer_id,
    }


def issue_token(officer: dict) -> str:
    payload = {
        "sub": officer["officer_id"],
        "email": officer["email"],
        "name": officer["name"],
        "designation": officer["designation"],
        "exp": int(time.time()) + settings.session_ttl_hours * 3600,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return f"{_b64e(raw)}.{_sign(raw)}"


def read_token(token: str) -> dict:
    """Validate signature and expiry. Raises AuthError on anything suspicious."""
    try:
        encoded, signature = token.split(".", 1)
        raw = _b64d(encoded)
    except (ValueError, TypeError) as exc:
        raise AuthError("malformed token") from exc

    if not hmac.compare_digest(signature, _sign(raw)):
        raise AuthError("token signature is not valid")

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AuthError("malformed token payload") from exc

    if payload.get("exp", 0) < time.time():
        raise AuthError("session has expired")

    return payload
