"""SQLite repository for admin users and Argon2id password / session management."""

from __future__ import annotations

import asyncio
import hashlib
import secrets
import time
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from nullroute.storage.db import Database

_PH = PasswordHasher()


def _hash_password_sync(password: str) -> str:
    return _PH.hash(password)


def _verify_password_sync(password_hash: str, password: str) -> bool:
    try:
        return bool(_PH.verify(password_hash, password))
    except VerifyMismatchError:
        return False


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class SessionInfo:
    user_id: int
    username: str
    csrf_token: str
    expires_at: float


class UsersRepo:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def has_any_user(self) -> bool:
        cur = await self.db.conn.execute("SELECT 1 FROM users LIMIT 1")
        return (await cur.fetchone()) is not None

    async def create_user(self, username: str, password: str) -> int:
        pw_hash = await asyncio.to_thread(_hash_password_sync, password)
        now = time.time()
        cur = await self.db.conn.execute(
            "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
            (username.strip(), pw_hash, now),
        )
        await self.db.conn.commit()
        return int(cur.lastrowid or 0)

    async def verify_credentials(self, username: str, password: str) -> int | None:
        cur = await self.db.conn.execute(
            "SELECT id, password_hash FROM users WHERE username = ?",
            (username.strip(),),
        )
        row = await cur.fetchone()
        if row is None:
            return None
        ok = await asyncio.to_thread(_verify_password_sync, str(row["password_hash"]), password)
        return int(row["id"]) if ok else None

    async def update_password(self, user_id: int, new_password: str) -> None:
        pw_hash = await asyncio.to_thread(_hash_password_sync, new_password)
        await self.db.conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (pw_hash, user_id),
        )
        await self.db.conn.commit()

    async def create_session(self, user_id: int, *, ttl_seconds: int = 86400) -> tuple[str, str]:
        raw_token = secrets.token_urlsafe(32)  # 256-bit random session token
        csrf_token = secrets.token_urlsafe(24)
        now = time.time()
        await self.db.conn.execute(
            """
            INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (hash_session_token(raw_token), user_id, csrf_token, now, now + ttl_seconds),
        )
        await self.db.conn.commit()
        return raw_token, csrf_token

    async def get_session(self, raw_token: str) -> SessionInfo | None:
        now = time.time()
        cur = await self.db.conn.execute(
            """
            SELECT s.user_id, u.username, s.csrf_token, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (hash_session_token(raw_token),),
        )
        row = await cur.fetchone()
        if row is None:
            return None
        if float(row["expires_at"]) <= now:
            await self.delete_session(raw_token)
            return None
        return SessionInfo(
            user_id=int(row["user_id"]),
            username=str(row["username"]),
            csrf_token=str(row["csrf_token"]),
            expires_at=float(row["expires_at"]),
        )

    async def delete_session(self, raw_token: str) -> None:
        await self.db.conn.execute(
            "DELETE FROM sessions WHERE token_hash = ?",
            (hash_session_token(raw_token),),
        )
        await self.db.conn.commit()

    async def prune_expired_sessions(self) -> None:
        await self.db.conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (time.time(),))
        await self.db.conn.commit()
