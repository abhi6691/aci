"""Session lifecycle management with friendly names and atomic local persistence."""

import json
import os
import random
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional


# Docker-style adjective-noun word lists for friendly session names
_ADJECTIVES = [
    "bold", "calm", "cool", "dark", "deep", "fair", "fast", "keen",
    "kind", "lazy", "long", "loud", "mild", "nice", "pure", "rich",
    "safe", "slim", "soft", "tall", "thin", "warm", "wide", "wild",
    "blue", "gold", "gray", "jade", "pink", "ruby", "sage", "teal",
]

_NOUNS = [
    "bear", "bird", "buck", "colt", "crow", "dawn", "deer", "dove",
    "dusk", "fawn", "fish", "frog", "gale", "hawk", "haze", "isle",
    "jade", "lake", "leaf", "moon", "moss", "palm", "peak", "pine",
    "pond", "rain", "reed", "reef", "rose", "sage", "star", "vale",
    "wave", "wind", "wolf", "wren",
]


def generate_name(existing_names: Optional[set] = None) -> str:
    """Generate a unique Docker-style adjective-noun session name.

    Args:
        existing_names: Set of names already in use. The generated name
            will not collide with any of these.

    Returns:
        A unique "adjective-noun" name like "calm-deer" or "bold-hawk".
        Falls back to appending random digits if all combinations are taken.
    """
    existing = existing_names or set()
    for _ in range(100):
        name = f"{random.choice(_ADJECTIVES)}-{random.choice(_NOUNS)}"
        if name not in existing:
            return name
    # Fallback: append random digits to avoid infinite loop
    return f"{random.choice(_ADJECTIVES)}-{random.choice(_NOUNS)}-{random.randint(10, 99)}"


@dataclass
class SessionRecord:
    """A single session entry persisted in sessions.json.

    Attributes:
        name: Friendly name (e.g., "calm-deer").
        session_id: UUID4 string used as invoke_inline_agent sessionId.
        region: AWS region this session was created in.
        created_at: ISO 8601 UTC timestamp of session creation.
        expires_at: ISO 8601 UTC timestamp when session expires.
        last_used_at: ISO 8601 UTC timestamp of last use.
        status: "active" or "killed".
    """

    name: str
    session_id: str
    region: str
    created_at: str
    expires_at: str
    last_used_at: str
    status: str = "active"

    @property
    def is_expired(self) -> bool:
        """Check if this session has expired based on local TTL."""
        now = datetime.now(timezone.utc)
        expires = datetime.fromisoformat(self.expires_at)
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return now >= expires


class SessionManager:
    """Manages session lifecycle with local state persistence.

    Sessions are stored in a JSON file at config_dir/sessions.json.
    All writes use atomic tempfile + os.replace to prevent corruption.
    Expired sessions are automatically cleaned on every load.

    When an agentcore_client is provided, session create/kill operations
    also call the remote bedrock-agentcore API. When None (for testing),
    only local state is managed with UUID4 session IDs.
    """

    DEFAULT_TTL_SECONDS = 3600  # 1 hour

    def __init__(
        self,
        config_dir: Path,
        region: str,
        ttl_seconds: int = DEFAULT_TTL_SECONDS,
        agentcore_client=None,
    ) -> None:
        self.sessions_file = config_dir / "sessions.json"
        self.region = region
        self.ttl_seconds = ttl_seconds
        self.agentcore_client = agentcore_client
        self._sessions: list[SessionRecord] = []
        self._load()

    def _load(self) -> None:
        """Load sessions from disk and auto-clean expired entries."""
        if not self.sessions_file.exists():
            self._sessions = []
            return

        try:
            with open(self.sessions_file) as f:
                data = json.load(f)
            self._sessions = [SessionRecord(**s) for s in data.get("sessions", [])]
            self._cleanup_expired()
        except (json.JSONDecodeError, TypeError, KeyError) as e:
            print(f"Warning: corrupt sessions file, resetting: {e}", file=sys.stderr)
            self._sessions = []

    def _save(self) -> None:
        """Atomically write sessions to disk using tempfile + os.replace."""
        data = {"sessions": [asdict(s) for s in self._sessions]}
        self.sessions_file.parent.mkdir(parents=True, exist_ok=True)

        fd, tmp_path = tempfile.mkstemp(
            dir=self.sessions_file.parent,
            suffix=".tmp",
        )
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp_path, self.sessions_file)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _cleanup_expired(self) -> None:
        """Remove expired and killed sessions from local state."""
        before = len(self._sessions)
        self._sessions = [
            s for s in self._sessions
            if s.status == "active" and not s.is_expired
        ]
        if len(self._sessions) != before:
            self._save()

    def create(self, name: Optional[str] = None) -> SessionRecord:
        """Create a new session with a friendly name.

        When an agentcore_client is set, calls start_code_interpreter_session
        to get a server-generated session ID. Otherwise falls back to UUID4
        for backward compatibility (tests).

        Args:
            name: Custom session name. Auto-generated if None.

        Returns:
            The newly created SessionRecord.

        Raises:
            ValueError: If a session with the given name already exists.
            RuntimeError: If the remote API call fails.
        """
        existing_names = {s.name for s in self._sessions}

        if name and name in existing_names:
            raise ValueError(f"Session name '{name}' already exists")

        session_name = name or generate_name(existing_names)
        now = datetime.now(timezone.utc)

        # Get session ID from API or generate locally
        if self.agentcore_client is not None:
            session_id = self.agentcore_client.start_session(
                name=session_name,
                timeout_seconds=self.ttl_seconds,
            )
        else:
            session_id = str(uuid.uuid4())

        session = SessionRecord(
            name=session_name,
            session_id=session_id,
            region=self.region,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=self.ttl_seconds)).isoformat(),
            last_used_at=now.isoformat(),
            status="active",
        )
        self._sessions.append(session)
        self._save()
        return session

    def get_by_name(self, name: str) -> Optional[SessionRecord]:
        """Find an active session by friendly name.

        Returns None if no active session matches.
        """
        for s in self._sessions:
            if s.name == name and s.status == "active" and not s.is_expired:
                return s
        return None

    def get_most_recent(self) -> Optional[SessionRecord]:
        """Get the most recently used active session.

        Returns None if no active sessions exist.
        """
        active = self.list_active()
        return active[0] if active else None

    def touch(self, session: SessionRecord) -> None:
        """Refresh last_used_at timestamp for a session.

        Only updates last_used_at. The expires_at is set once at creation
        (or recovery) to reflect the server-side TTL, and is not refreshed
        on reconnect.
        """
        session.last_used_at = datetime.now(timezone.utc).isoformat()
        self._save()

    def replace_session(self, name: str, new_session_id: str) -> SessionRecord:
        """Replace a session's ID and refresh its expiry (used after session recovery).

        Finds the active session by name, updates its session_id and
        timestamps, and persists to disk.

        Args:
            name: Session name to update.
            new_session_id: The new server-side session ID.

        Returns:
            The updated SessionRecord.

        Raises:
            ValueError: If no active session with the given name exists.
        """
        session = self.get_by_name(name)
        if session is None:
            raise ValueError(f"No active session named '{name}'")

        now = datetime.now(timezone.utc)
        session.session_id = new_session_id
        session.last_used_at = now.isoformat()
        session.expires_at = (
            now + timedelta(seconds=self.ttl_seconds)
        ).isoformat()
        self._save()
        return session

    def get_or_create(
        self, force_new: bool = False
    ) -> tuple[SessionRecord, bool]:
        """Get the most recent active session, or create a new one.

        Args:
            force_new: If True, always create a new session.

        Returns:
            Tuple of (session, created) where created is True if new.
        """
        if not force_new:
            session = self.get_most_recent()
            if session is not None:
                self.touch(session)
                return session, False

        session = self.create()
        return session, True

    def kill(self, name: Optional[str] = None) -> Optional[SessionRecord]:
        """Kill a session by name, or the most recent active session.

        When an agentcore_client is set, calls stop_code_interpreter_session
        to terminate the remote session. Handles already-stopped or expired
        sessions gracefully (logs warning, proceeds with local cleanup).

        Args:
            name: Session name to kill. If None, kills the most recent.

        Returns:
            The killed SessionRecord, or None if no session found.
        """
        if name is not None:
            session = self.get_by_name(name)
        else:
            session = self.get_most_recent()

        if session is None:
            return None

        # Stop remote session if client is available
        if self.agentcore_client is not None:
            try:
                self.agentcore_client.stop_session(session_id=session.session_id)
            except (RuntimeError, Exception) as e:
                print(
                    f"Warning: Could not stop remote session: {e}",
                    file=sys.stderr,
                )

        session.status = "killed"
        self._save()
        # Remove killed session from active list
        self._sessions = [s for s in self._sessions if s.status == "active"]
        self._save()
        return session

    def kill_all(self) -> int:
        """Kill all active sessions.

        Returns:
            Number of sessions killed.
        """
        active = [s for s in self._sessions if s.status == "active"]
        count = len(active)
        for s in active:
            s.status = "killed"
        self._sessions = [s for s in self._sessions if s.status == "active"]
        self._save()
        return count

    def list_active(self) -> list[SessionRecord]:
        """List active sessions sorted by most recently used first."""
        active = [
            s for s in self._sessions
            if s.status == "active" and not s.is_expired
        ]
        active.sort(
            key=lambda s: datetime.fromisoformat(s.last_used_at),
            reverse=True,
        )
        return active

    def list_all(self) -> list[SessionRecord]:
        """List all sessions (including killed) sorted by most recently used first."""
        all_sessions = list(self._sessions)
        all_sessions.sort(
            key=lambda s: datetime.fromisoformat(s.last_used_at),
            reverse=True,
        )
        return all_sessions
