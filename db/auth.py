import hashlib
import hmac
import os
import sqlite3
from typing import Any

from db.database import create_user, get_user_by_username

VALID_ROLES = {"admin", "user"}

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
HASH_LEN = 64
SALT_LEN = 16

class PermissionError(Exception):
    """Raised when a user lacks the required role for an action."""

def hash_password(password: str) -> str:
    """Hash a plaintext password using scrypt with a random salt.

    Stored format: scrypt$<salt_hex>$<dk_hex>
    """
    if not isinstance(password, str) or not password:
        raise ValueError("Password must be a non-empty string.")

    salt = os.urandom(SALT_LEN)
    dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=HASH_LEN,
    )
    return f"scrypt${salt.hex()}${dk.hex()}"

def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored scrypt hash."""
    if not password or not stored_hash:
        return False

    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False

    try:
        salt = bytes.fromhex(parts[1])
        expected_dk = bytes.fromhex(parts[2])
    except ValueError:
        return False

    actual_dk = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=len(expected_dk),
    )
    return hmac.compare_digest(actual_dk, expected_dk)

def register_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
    role: str = "user",
) -> int:
    """Validate inputs, hash password, and insert a new user row."""
    clean_username = (username or "").strip()
    if not clean_username:
        raise ValueError("Username cannot be empty.")

    if role not in VALID_ROLES:
        raise ValueError(f"Invalid role '{role}'. Expected one of: {sorted(VALID_ROLES)}")

    if get_user_by_username(conn, clean_username) is not None:
        raise ValueError(f"Username '{clean_username}' already exists.")

    pw_hash = hash_password(password)
    return create_user(conn, clean_username, pw_hash, role=role)

def ensure_default_user(
    conn: sqlite3.Connection,
    username: str = "admin",
    password: str = "admin123",
    role: str = "admin",
) -> int:
    """Ensure a default user exists."""
    existing = get_user_by_username(conn, username.strip())
    if existing is not None:
        return int(existing["user_id"])
    return register_user(conn, username, password, role=role)

def authenticate_user(
    conn: sqlite3.Connection,
    username: str,
    password: str,
) -> dict[str, Any] | None:
    """Return safe user dict (without password_hash) on success, else None."""
    row = get_user_by_username(conn, (username or "").strip())
    if row is None:
        return None

    if not verify_password(password, row["password_hash"]):
        return None

    return {
        "user_id": int(row["user_id"]),
        "username": row["username"],
        "role": row["role"],
        "created_at": row["created_at"],
    }

def has_role(user: dict[str, Any] | sqlite3.Row | None, required_role: str) -> bool:
    if not user:
        return False
    return user["role"] == required_role

def require_role(user: dict[str, Any] | sqlite3.Row | None, required_role: str = "admin") -> None:
    """Raise PermissionError if the user does not match required_role."""
    if not has_role(user, required_role):
        raise PermissionError(f"Action requires '{required_role}' role.")