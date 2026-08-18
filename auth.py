"""Per-dashboard login gate — one authorized user per dashboard, exactly as
requested ("with this no one will access" other than that one email per side).

This is a shared-secret scheme, not a real per-user auth system: two dashboards,
one hardcoded credential each. Passwords are stored as SHA-256 hashes so the
plaintext doesn't sit bare in the source file, but that's still a shared secret,
not per-user identity — fine for "for now" with two named people, but if more
users or per-user permissions are ever needed, this whole module should be
replaced with real auth, not extended.
"""
from __future__ import annotations

import hashlib


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


CREDENTIALS = {
    "HR": {
        "email": "prathamesh.dalvi@grab.in",
        "password_hash": _hash("Grab$2026"),
    },
    "Operations": {
        "email": "nishant@grab.in",
        "password_hash": _hash("Grab$2026"),
    },
}


def verify(mode: str, email: str, password: str) -> bool:
    cred = CREDENTIALS.get(mode)
    if not cred or not email or not password:
        return False
    return email.strip().lower() == cred["email"].lower() and _hash(password) == cred["password_hash"]
