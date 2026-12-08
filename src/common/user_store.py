# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Users for session sign-in (``AUTH_MODE=session``).

Two backends behind one interface:

* ``FirestoreUserStore``: collection ``studio_users`` (doc id = lowercased
  email) in the app's Firestore database. Used on Cloud Run.
* ``FileUserStore``: a JSON file (default ``.local/users.json``, gitignored)
  for local development without Google Cloud credentials.

``USER_STORE`` picks one (``firestore`` or ``file``). When unset, local envs
use the file and everything else uses Firestore.

Records: ``email, name, role, active, password_hash, created_at, last_login``.
``public_user`` strips the hash before anything leaves this module for the UI.
"""

from __future__ import annotations

import datetime
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from common.identity import LOCAL_APP_ENVS
from common.passwords import hash_password, password_problem

logger = logging.getLogger(__name__)

ROLE_ADMIN = "admin"
ROLE_USER = "user"
ROLES = (ROLE_ADMIN, ROLE_USER)

USERS_COLLECTION = "studio_users"
DEFAULT_FILE_PATH = os.path.join(".local", "users.json")

# name@domain.tld: a dotted domain and a letters-only TLD (so "x@a" is refused).
_EMAIL_RE = re.compile(
    r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$",
)


class UserStoreError(Exception):
    """A user can't be created or changed (shown to the admin as-is)."""


def normalize_email(email: str | None) -> str:
    return (email or "").strip().lower()


def valid_email(email: str | None) -> bool:
    """True for a real-looking address (already normalised or not)."""
    key = normalize_email(email)
    local = key.split("@", 1)[0]
    return len(key) <= 254 and len(local) <= 64 and bool(_EMAIL_RE.match(key))


def super_admin_email() -> str:
    """The owner account: the one admin who may change other admins.

    ``SUPER_ADMIN_EMAIL`` when set. Otherwise the first admin the app made
    (``BOOTSTRAP_ADMIN_EMAIL``), and failing that the oldest admin account,
    so there is always an owner: the deploy script never set the variable,
    which left every admin unable to change the others.
    """
    for name in ("SUPER_ADMIN_EMAIL", "BOOTSTRAP_ADMIN_EMAIL"):
        email = normalize_email(os.environ.get(name))
        if email:
            return email
    return _oldest_admin()


_OWNER_TTL = 60.0  # seconds the oldest-admin answer is reused
_owner_cache: dict[str, Any] = {"email": "", "at": 0.0, "store": None}


def _oldest_admin() -> str:
    """The admin with the earliest ``created_at`` (cached for a minute)."""
    store = get_user_store()
    now = time.monotonic()
    if _owner_cache["store"] is store and now - _owner_cache["at"] < _OWNER_TTL:
        return _owner_cache["email"]
    try:
        admins = [r for r in store.list_users() if r.get("role") == ROLE_ADMIN]
    except Exception as exc:  # noqa: BLE001 - no owner beats a crash
        logger.warning("Could not list users for the owner: %s", type(exc).__name__)
        return ""
    admins.sort(key=lambda r: (r.get("created_at") or "9999", r.get("email") or ""))
    email = normalize_email(admins[0].get("email")) if admins else ""
    _owner_cache.update(email=email, at=now, store=store)
    return email


def _now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


def public_user(record: dict) -> dict:
    """Return a copy of a user record that is safe to show (no hash)."""
    return {
        "email": record.get("email", ""),
        "name": record.get("name", ""),
        "role": record.get("role", ROLE_USER),
        "active": bool(record.get("active", False)),
        # Accounts made before email confirmation existed count as confirmed.
        "verified": record.get("verified", True) is not False,
        "created_at": record.get("created_at") or "",
        "last_login": record.get("last_login") or "",
    }


USED_MODELS_KEEP = 100


class UserStore:
    """Shared logic; subclasses implement ``_get``, ``_put`` and ``_all``."""

    def _get(self, email: str) -> dict | None:  # pragma: no cover - abstract
        raise NotImplementedError

    def _put(self, email: str, record: dict) -> None:  # pragma: no cover
        raise NotImplementedError

    def _all(self) -> list[dict]:  # pragma: no cover - abstract
        raise NotImplementedError

    def _remove(self, email: str) -> None:  # pragma: no cover - abstract
        raise NotImplementedError

    def delete(self, email: str) -> bool:
        """Remove a disabled account. Only disabled ones: disable first, so a
        delete never signs anyone out mid-session by surprise."""
        key = normalize_email(email)
        record = self._get(key) if key else None
        if record is None:
            return False
        if record.get("active"):
            raise UserStoreError("Disable the account before deleting it.")
        self._remove(key)
        return True

    # --- reads --------------------------------------------------------- #
    def get(self, email: str) -> dict | None:
        key = normalize_email(email)
        return self._get(key) if key else None

    def list_users(self) -> list[dict]:
        return sorted(self._all(), key=lambda r: r.get("email", ""))

    def has_active_admin(self) -> bool:
        return any(r.get("role") == ROLE_ADMIN and r.get("active") for r in self._all())

    def active_admin_count(self) -> int:
        return sum(
            1 for r in self._all() if r.get("role") == ROLE_ADMIN and r.get("active")
        )

    # --- writes -------------------------------------------------------- #
    def create(
        self,
        *,
        email: str,
        name: str,
        role: str,
        password: str,
        verified: bool = True,
    ) -> dict:
        """Add a user. `verified=False` means they must open a confirmation
        link (common.verify_link) before they can sign in."""
        key = normalize_email(email)
        if not valid_email(key):
            raise UserStoreError("Enter a valid email.")
        if role not in ROLES:
            raise UserStoreError("Pick a role.")
        if self._get(key) is not None:
            raise UserStoreError("A user with this email already exists.")
        record = {
            "email": key,
            "name": (name or "").strip()[:120] or key.split("@", 1)[0],
            "role": role,
            "active": True,
            "verified": verified,
            "password_hash": hash_password(password),
            "created_at": _now(),
            "last_login": None,
        }
        self._put(key, record)
        return record

    def update(self, email: str, **fields) -> dict:
        key = normalize_email(email)
        record = self._get(key)
        if record is None:
            raise UserStoreError("No such user.")
        allowed = {"name", "role", "active", "verified", "password_hash", "last_login", "used_models"}
        unknown = set(fields) - allowed
        if unknown:
            raise UserStoreError(f"Can't change {', '.join(sorted(unknown))}.")
        if "role" in fields and fields["role"] not in ROLES:
            raise UserStoreError("Pick a role.")
        record = {**record, **fields}
        self._put(key, record)
        return record

    def used_models(self, email: str) -> list[str]:
        """Models this person has generated with (the NEW badge hides for them)."""
        record = self.get(email) or {}
        return [str(m) for m in record.get("used_models") or []]

    def mark_model_used(self, email: str, model: str) -> bool:
        """Remember a model the person generated with; True when it was new."""
        record = self.get(email)
        if record is None or not model:
            return False
        used = [str(m) for m in record.get("used_models") or []]
        if model in used:
            return False
        self.update(email, used_models=(used + [model])[-USED_MODELS_KEEP:])
        return True

    def set_password(self, email: str, password: str) -> dict:
        return self.update(email, password_hash=hash_password(password))

    def record_login(self, email: str) -> None:
        try:
            self.update(email, last_login=_now())
        except Exception as exc:  # noqa: BLE001 - never block a login on this
            logger.warning("Could not record last login: %s", type(exc).__name__)


class FileUserStore(UserStore):
    """JSON file store for local development (one process)."""

    def __init__(self, path: str | os.PathLike):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _load(self) -> dict[str, dict]:
        try:
            with self.path.open(encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return {}
        return data if isinstance(data, dict) else {}

    def _get(self, email: str) -> dict | None:
        with self._lock:
            record = self._load().get(email)
        return dict(record) if record else None

    def _put(self, email: str, record: dict) -> None:
        with self._lock:
            data = self._load()
            data[email] = record
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, sort_keys=True)
            os.replace(tmp, self.path)

    def _all(self) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._load().values()]

    def _remove(self, email: str) -> None:
        with self._lock:
            data = self._load()
            if data.pop(email, None) is None:
                return
            tmp = self.path.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, sort_keys=True)
            os.replace(tmp, self.path)


class FirestoreUserStore(UserStore):
    """Firestore store (collection ``studio_users``)."""

    def __init__(self, client=None, collection: str = USERS_COLLECTION):
        if client is None:
            from config.firebase_config import FirebaseClient

            client = FirebaseClient(
                database_id=os.environ.get("GENMEDIA_FIREBASE_DB", "(default)"),
            ).get_client()
        if client is None:
            raise UserStoreError("Firestore is not available for the users store.")
        self._col = client.collection(collection)

    def _get(self, email: str) -> dict | None:
        snap = self._col.document(email).get()
        return snap.to_dict() if snap.exists else None

    def _put(self, email: str, record: dict) -> None:
        self._col.document(email).set(record)

    def _all(self) -> list[dict]:
        return [doc.to_dict() for doc in self._col.stream()]

    def _remove(self, email: str) -> None:
        self._col.document(email).delete()


_store: UserStore | None = None
_store_lock = threading.Lock()


def _backend_name() -> str:
    configured = (os.environ.get("USER_STORE") or "").strip().lower()
    if configured in ("file", "firestore"):
        return configured
    is_local = os.environ.get("APP_ENV", "") in LOCAL_APP_ENVS and not os.environ.get(
        "K_SERVICE",
    )
    return "file" if is_local else "firestore"


def get_user_store() -> UserStore:
    """Return the process-wide users store (created on first use)."""
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                if _backend_name() == "file":
                    _store = FileUserStore(
                        os.environ.get("USER_STORE_PATH") or DEFAULT_FILE_PATH,
                    )
                else:
                    _store = FirestoreUserStore()
    return _store


def set_user_store(store: UserStore | None) -> None:
    """Swap the store (tests)."""
    global _store
    _store = store


def bootstrap_admin() -> bool:
    """Create the first admin from env vars if the store has no active admin.

    Reads ``BOOTSTRAP_ADMIN_EMAIL`` and ``BOOTSTRAP_ADMIN_PASSWORD``. Returns
    True when a user was created or re-activated. Never logs the password.
    """
    email = normalize_email(os.environ.get("BOOTSTRAP_ADMIN_EMAIL"))
    password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD") or ""
    if not email or not password:
        return False
    if password_problem(password):
        logger.error("BOOTSTRAP_ADMIN_PASSWORD is too short; no admin created.")
        return False
    store = get_user_store()
    if store.has_active_admin():
        return False
    if store.get(email) is None:
        store.create(email=email, name="Admin", role=ROLE_ADMIN, password=password)
    else:
        store.update(email, role=ROLE_ADMIN, active=True)
        store.set_password(email, password)
    logger.warning("Created the first admin account for %s.", email)
    return True
