"""Mots de passe (PBKDF2-SHA256) et jetons JWT."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from . import config

ITERATIONS = 100_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, digest = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(iterations))
        return hmac.compare_digest(base64.b64encode(dk).decode(), digest)
    except (ValueError, TypeError):
        return False


def create_token(subject: str, role: str = "merchant") -> str:
    """Jeton de session. Le rôle (commerçant ou administrateur) est signé avec l'identifiant."""
    payload = {"sub": subject, "role": role, "exp": datetime.now(timezone.utc) + timedelta(hours=config.TOKEN_HOURS)}
    return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")


def decode_claims(token: str) -> dict | None:
    try:
        return jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def decode_token(token: str, role: str = "merchant") -> str | None:
    """Identifiant porté par le jeton, seulement s'il a été émis pour ce rôle."""
    claims = decode_claims(token)
    if not claims or claims.get("role", "merchant") != role:
        return None
    return claims.get("sub")


def create_ticket(claims: dict, minutes: int) -> str:
    """Jeton court pour terminer une inscription commencée avec Google (ne permet pas d'ouvrir une session)."""
    payload = {**claims, "role": "google_signup", "exp": datetime.now(timezone.utc) + timedelta(minutes=minutes)}
    return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")


def decode_ticket(token: str) -> dict | None:
    claims = decode_claims(token) if token else None
    return claims if claims and claims.get("role") == "google_signup" and claims.get("email") else None
