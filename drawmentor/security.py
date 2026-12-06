from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, HTTPException, Request

from drawmentor.config import get_settings


@dataclass(frozen=True)
class AuthPrincipal:
    user_id: str
    student_id: str | None
    role: str  # "student" | "admin" | "local_anonymous"
    authenticated: bool


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def hash_password(password: str, *, iterations: int = 200_000) -> str:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64url_encode(salt)}${_b64url_encode(dk)}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algo, iters_str, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iters_str)
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(dk_b64)
    except Exception:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def create_access_token(
    *,
    user_id: str,
    student_id: str,
    role: str = "student",
    secret: str | None = None,
    ttl_seconds: int | None = None,
) -> str:
    settings = get_settings()
    signing_key = (secret or settings.auth_secret_key).encode("utf-8")
    now = int(time.time())
    exp = now + int(ttl_seconds if ttl_seconds is not None else settings.auth_token_ttl_seconds)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "student_id": student_id,
        "role": role,
        "iat": now,
        "exp": exp,
    }
    h_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    sig = hmac.new(signing_key, signing_input, hashlib.sha256).digest()
    return f"{h_seg}.{p_seg}.{_b64url_encode(sig)}"


def decode_access_token(token: str, *, secret: str | None = None) -> AuthPrincipal:
    settings = get_settings()
    signing_key = (secret or settings.auth_secret_key).encode("utf-8")
    parts = (token or "").split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format.")
    h_seg, p_seg, s_seg = parts
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    expected_sig = hmac.new(signing_key, signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_seg)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid token signature.")
    payload: dict[str, Any] = json.loads(_b64url_decode(p_seg).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired.")
    return AuthPrincipal(
        user_id=str(payload["sub"]),
        student_id=str(payload["student_id"]) if payload.get("student_id") else None,
        role=str(payload.get("role", "student")),
        authenticated=True,
    )


def extract_bearer_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    query_token = request.query_params.get("token")
    if query_token:
        return query_token.strip()
    return None


def get_current_principal(request: Request) -> AuthPrincipal:
    settings = get_settings()
    token = extract_bearer_token(request)
    if settings.effective_auth_mode == "disabled":
        if token:
            try:
                return decode_access_token(token)
            except Exception:
                pass
        return AuthPrincipal(
            user_id="local-dev",
            student_id=None,
            role="local_anonymous",
            authenticated=False,
        )

    if not token:
        raise HTTPException(status_code=401, detail="authentication_required")
    try:
        return decode_access_token(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"invalid_token:{exc}") from exc


def enforce_student_access(student_id: str, principal: AuthPrincipal) -> None:
    settings = get_settings()
    if settings.effective_auth_mode == "disabled":
        return
    if not principal.authenticated:
        raise HTTPException(status_code=401, detail="authentication_required")
    if principal.role == "admin":
        return
    if principal.student_id != student_id:
        raise HTTPException(status_code=403, detail="forbidden_cross_student_access")
