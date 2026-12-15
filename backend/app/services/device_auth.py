"""
Device-code sign-in (RFC 8628 style) for clients without a cookie session.

The Word add-in's task pane runs in a sandboxed browser that cannot share the
web app's httpOnly cookies, so it signs in the way a TV app does: it asks for
a code, shows the short user code, and polls until someone signed in to the
web app approves that code on the ``/device`` page. The approval binds the
pending code to the approver's account; the next poll issues a session.

State lives in Redis, with a process-local fallback only in debug mode
when no Redis client is available. Storage is keyed by a hash of
the device code, never the code itself, so a copy of Redis does not hand out
sessions. The user code is looked up through a second key, also hashed.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from threading import RLock
from typing import Literal

from app.config import settings
from app.exceptions import ServiceUnavailableError
from app.redis_utils import RedisError, get_redis, require_redis
from app.services.device_code_store import require_device_store, transition

_STORE_ERRORS = (RedisError, ConnectionError, TimeoutError, OSError, RuntimeError)

# Letters and digits that are hard to confuse when read off a screen and typed
# into another one: no 0/O, 1/I/L, 8/B, 5/S, 2/Z.
_USER_CODE_ALPHABET = "ACDEFGHJKMNPQRTUVWXY34679"
_USER_CODE_LENGTH = 8

PollStatus = Literal["authorization_pending", "slow_down", "expired_token", "access_denied"]


@dataclass(frozen=True)
class DeviceCodeGrant:
    """What ``start`` hands the client."""

    device_code: str
    user_code: str
    expires_in: int
    interval: int


@dataclass(frozen=True)
class DevicePollResult:
    """Outcome of one poll: a protocol status, or the approving user's id."""

    status: PollStatus | Literal["approved"]
    user_id: str | None = None


def normalize_user_code(raw: str) -> str:
    """``abcd-efgh`` / ``ABCD EFGH`` / ``abcdefgh`` -> ``ABCDEFGH``."""
    return "".join(ch for ch in raw.upper() if ch.isalnum())


def format_user_code(code: str) -> str:
    """``ABCDEFGH`` -> ``ABCD-EFGH`` for display."""
    return f"{code[:4]}-{code[4:]}" if len(code) == _USER_CODE_LENGTH else code


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class DeviceAuthService:
    """Pending device codes: start, approve or deny on the web, poll from the device."""

    def __init__(self) -> None:
        # In-memory fallback: {device_hash: state}, {user_code: device_hash}.
        self._states: dict[str, dict] = {}
        self._by_user_code: dict[str, str] = {}
        self._memory_lock = RLock()

    # -- storage -----------------------------------------------------------

    @staticmethod
    def _device_key(device_hash: str) -> str:
        return f"device_auth:code:{device_hash}"

    @staticmethod
    def _user_code_key(user_code: str) -> str:
        return f"device_auth:user:{_hash(user_code)}"

    def _ttl_left(self, state: dict) -> int:
        return max(1, int(state["expires_at"] - time.time()))

    @staticmethod
    def _client():
        client = get_redis() if settings.debug else require_redis()
        return require_device_store(client, debug=settings.debug)

    def _save(self, device_hash: str, state: dict, *, expected: dict | None = None) -> bool:
        client = self._client()
        if client is not None:
            return transition(
                client,
                self._device_key(device_hash),
                self._user_code_key(state["user_code"]),
                device_hash,
                expected=expected,
                replacement=state,
                ttl=self._ttl_left(state),
            )
        with self._memory_lock:
            self._expire_memory()
            current = self._states.get(device_hash)
            mapping = self._by_user_code.get(state["user_code"])
            if expected is None:
                if current is not None or mapping is not None:
                    return False
            elif current != expected or mapping != device_hash:
                return False
            self._states[device_hash] = dict(state)
            self._by_user_code[state["user_code"]] = device_hash
            return True

    def _load(self, device_hash: str) -> dict | None:
        client = self._client()
        if client is not None:
            try:
                raw = client.get(self._device_key(device_hash))
                if not raw:
                    return None
                state = json.loads(raw)
                if not isinstance(state, dict):
                    raise ValueError("Invalid device state")
                if state["expires_at"] <= time.time():
                    return None
                return state
            except (*_STORE_ERRORS, ValueError, KeyError, TypeError):
                raise ServiceUnavailableError("Device sign-in temporarily unavailable") from None
        with self._memory_lock:
            self._expire_memory()
            state = self._states.get(device_hash)
            return dict(state) if state is not None else None

    def _device_hash_for_user_code(self, user_code: str) -> str | None:
        client = self._client()
        if client is not None:
            try:
                found = client.get(self._user_code_key(user_code))
                return str(found) if found else None
            except _STORE_ERRORS:
                raise ServiceUnavailableError("Device sign-in temporarily unavailable") from None
        with self._memory_lock:
            self._expire_memory()
            return self._by_user_code.get(user_code)

    def _delete(self, device_hash: str, state: dict) -> bool:
        client = self._client()
        if client is not None:
            return transition(
                client,
                self._device_key(device_hash),
                self._user_code_key(state["user_code"]),
                device_hash,
                expected=state,
                replacement=None,
                ttl=self._ttl_left(state),
            )
        with self._memory_lock:
            self._expire_memory()
            if (
                self._states.get(device_hash) != state
                or self._by_user_code.get(state["user_code"]) != device_hash
            ):
                return False
            self._states.pop(device_hash, None)
            self._by_user_code.pop(state["user_code"], None)
            return True

    def _expire_memory(self) -> None:
        now = time.time()
        for device_hash, state in list(self._states.items()):
            if state["expires_at"] <= now:
                self._states.pop(device_hash, None)
                self._by_user_code.pop(state["user_code"], None)

    # -- protocol ----------------------------------------------------------

    def start(self) -> DeviceCodeGrant:
        """Mint a pending code pair. The device keeps ``device_code`` secret."""
        device_code = secrets.token_urlsafe(32)
        device_hash = _hash(device_code)
        # Retry on the (astronomically unlikely) user-code collision so two
        # pending devices can never share a code.
        for _ in range(5):
            user_code = "".join(
                secrets.choice(_USER_CODE_ALPHABET) for _ in range(_USER_CODE_LENGTH)
            )
            now = time.time()
            state = {
                "user_code": user_code,
                "status": "pending",
                "user_id": None,
                "created_at": now,
                "expires_at": now + settings.device_code_ttl,
                "last_poll": 0.0,
            }
            if self._save(device_hash, state):
                return DeviceCodeGrant(
                    device_code=device_code,
                    user_code=format_user_code(user_code),
                    expires_in=settings.device_code_ttl,
                    interval=settings.device_code_interval,
                )
        raise ServiceUnavailableError("Could not allocate a device code; try again")

    def _pending_state_for_user_code(self, raw_user_code: str) -> tuple[str, dict] | None:
        user_code = normalize_user_code(raw_user_code)
        if len(user_code) != _USER_CODE_LENGTH:
            return None
        device_hash = self._device_hash_for_user_code(user_code)
        if device_hash is None:
            return None
        state = self._load(device_hash)
        if state is None or state.get("user_code") != user_code:
            return None
        return device_hash, state

    def lookup(self, raw_user_code: str) -> str | None:
        """The status of a user code ("pending"/"approved"/"denied"), or None if unknown."""
        found = self._pending_state_for_user_code(raw_user_code)
        return None if found is None else str(found[1]["status"])

    def approve(self, raw_user_code: str, user_id: str) -> bool:
        """Bind a pending user code to ``user_id``. False when unknown or expired.

        Raises ``ValueError`` when the code has already been decided, so a
        second approval cannot swap the account a device is about to receive.
        """
        found = self._pending_state_for_user_code(raw_user_code)
        if found is None:
            return False
        device_hash, state = found
        if state["status"] != "pending":
            raise ValueError("This code has already been used.")
        if not self._save(
            device_hash, {**state, "status": "approved", "user_id": user_id}, expected=state
        ):
            raise ValueError("This code has changed or expired.")
        return True

    def deny(self, raw_user_code: str) -> bool:
        """Refuse a pending user code. False when unknown or expired."""
        found = self._pending_state_for_user_code(raw_user_code)
        if found is None:
            return False
        device_hash, state = found
        if state["status"] != "pending":
            raise ValueError("This code has already been used.")
        if not self._save(device_hash, {**state, "status": "denied"}, expected=state):
            raise ValueError("This code has changed or expired.")
        return True

    def poll(self, device_code: str) -> DevicePollResult:
        """One poll from the device. An approved code is consumed on the way out."""
        device_hash = _hash(device_code)
        state = self._load(device_hash)
        if state is None:
            return DevicePollResult("expired_token")
        now = time.time()
        if state["expires_at"] <= now:
            self._delete(device_hash, state)
            return DevicePollResult("expired_token")
        if state["status"] == "denied":
            return DevicePollResult(
                "access_denied" if self._delete(device_hash, state) else "expired_token"
            )
        if now - float(state.get("last_poll") or 0.0) < settings.device_code_interval:
            # Polling faster than the advertised interval; the client must back
            # off, and the pending code stays as it was.
            self._save(device_hash, {**state, "last_poll": now}, expected=state)
            return DevicePollResult("slow_down")
        if state["status"] == "approved" and state.get("user_id"):
            if self._delete(device_hash, state):
                return DevicePollResult("approved", user_id=str(state["user_id"]))
            return DevicePollResult("authorization_pending")
        self._save(device_hash, {**state, "last_poll": now}, expected=state)
        return DevicePollResult("authorization_pending")


device_auth_service = DeviceAuthService()
