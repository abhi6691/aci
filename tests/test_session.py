"""Unit tests for SessionManager, SessionRecord, and generate_name."""

import json
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from aci.session import SessionManager, SessionRecord, generate_name


class TestGenerateName:
    """Tests for Docker-style name generation."""

    def test_generates_adjective_noun_format(self):
        """Name follows adjective-noun pattern separated by hyphen."""
        name = generate_name()
        parts = name.split("-")
        assert len(parts) == 2, f"Expected 'adj-noun' format, got '{name}'"
        assert all(p.isalpha() for p in parts), f"Non-alpha parts in '{name}'"

    def test_avoids_existing_names(self):
        """Generated names don't collide with existing names."""
        existing = set()
        for _ in range(50):
            name = generate_name(existing_names=existing)
            assert name not in existing, f"Collision: '{name}' already in set"
            existing.add(name)

    def test_unique_names(self):
        """Multiple calls produce unique names."""
        names = {generate_name() for _ in range(20)}
        # With 1152 combinations and 20 draws, collisions are rare but possible.
        # At minimum we should get more than 10 unique.
        assert len(names) >= 10

    def test_fallback_with_digits(self):
        """Fallback appends digits when all simple names are taken."""
        # Create a massive existing set that includes all simple combos
        # by using a set that contains any name returned by random.choice
        from aci.session import _ADJECTIVES, _NOUNS

        all_names = {f"{a}-{n}" for a in _ADJECTIVES for n in _NOUNS}
        name = generate_name(existing_names=all_names)
        # Should have digits appended
        parts = name.split("-")
        assert len(parts) == 3, f"Expected fallback with digits, got '{name}'"
        assert parts[2].isdigit(), f"Expected digits in fallback, got '{name}'"


class TestSessionRecord:
    """Tests for SessionRecord dataclass."""

    def test_is_expired_false_for_future(self):
        """Session with future expires_at is not expired."""
        future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        record = SessionRecord(
            name="test",
            session_id="abc-123",
            region="us-west-2",
            created_at=datetime.now(timezone.utc).isoformat(),
            expires_at=future,
            last_used_at=datetime.now(timezone.utc).isoformat(),
            status="active",
        )
        assert not record.is_expired

    def test_is_expired_true_for_past(self):
        """Session with past expires_at is expired."""
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        record = SessionRecord(
            name="test",
            session_id="abc-123",
            region="us-west-2",
            created_at=datetime.now(timezone.utc).isoformat(),
            expires_at=past,
            last_used_at=datetime.now(timezone.utc).isoformat(),
            status="active",
        )
        assert record.is_expired

    def test_dataclass_roundtrip(self):
        """asdict -> SessionRecord(**dict) produces equivalent record."""
        now = datetime.now(timezone.utc).isoformat()
        original = SessionRecord(
            name="test-sess",
            session_id="abc-123",
            region="us-west-2",
            created_at=now,
            expires_at=now,
            last_used_at=now,
            status="active",
        )
        d = asdict(original)
        restored = SessionRecord(**d)
        assert restored.name == original.name
        assert restored.session_id == original.session_id
        assert restored.region == original.region
        assert restored.status == original.status


class TestSessionManager:
    """Tests for SessionManager CRUD operations."""

    def test_create_session_default_name(self, tmp_path):
        """create() returns session with auto-generated adjective-noun name."""
        mgr = SessionManager(tmp_path, "us-west-2")
        session = mgr.create()
        parts = session.name.split("-")
        assert len(parts) == 2
        assert session.status == "active"
        assert len(session.session_id) == 36  # UUID4 format

    def test_create_session_custom_name(self, tmp_path):
        """create(name='my-test') uses the provided name."""
        mgr = SessionManager(tmp_path, "us-west-2")
        session = mgr.create(name="my-test")
        assert session.name == "my-test"

    def test_create_duplicate_name_raises(self, tmp_path):
        """Creating two sessions with the same name raises ValueError."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create(name="dupe")
        with pytest.raises(ValueError, match="already exists"):
            mgr.create(name="dupe")

    def test_get_by_name_found(self, tmp_path):
        """get_by_name returns session when name matches."""
        mgr = SessionManager(tmp_path, "us-west-2")
        created = mgr.create(name="find-me")
        found = mgr.get_by_name("find-me")
        assert found is not None
        assert found.session_id == created.session_id

    def test_get_by_name_not_found(self, tmp_path):
        """get_by_name returns None for nonexistent name."""
        mgr = SessionManager(tmp_path, "us-west-2")
        assert mgr.get_by_name("nope") is None

    def test_get_most_recent(self, tmp_path):
        """get_most_recent returns the session used most recently."""
        mgr = SessionManager(tmp_path, "us-west-2")
        s1 = mgr.create(name="first")
        s2 = mgr.create(name="second")
        recent = mgr.get_most_recent()
        assert recent is not None
        assert recent.name == "second"

    def test_get_most_recent_empty(self, tmp_path):
        """get_most_recent returns None when no sessions exist."""
        mgr = SessionManager(tmp_path, "us-west-2")
        assert mgr.get_most_recent() is None

    def test_get_or_create_resumes(self, tmp_path):
        """get_or_create returns existing session when one exists."""
        mgr = SessionManager(tmp_path, "us-west-2")
        created = mgr.create(name="existing")
        session, was_created = mgr.get_or_create()
        assert was_created is False
        assert session.name == "existing"

    def test_get_or_create_creates_when_empty(self, tmp_path):
        """get_or_create creates new session when none exist."""
        mgr = SessionManager(tmp_path, "us-west-2")
        session, was_created = mgr.get_or_create()
        assert was_created is True
        assert session.status == "active"

    def test_get_or_create_force_new(self, tmp_path):
        """get_or_create(force_new=True) creates new even when sessions exist."""
        mgr = SessionManager(tmp_path, "us-west-2")
        first = mgr.create(name="existing")
        session, was_created = mgr.get_or_create(force_new=True)
        assert was_created is True
        assert session.name != "existing"

    def test_kill_by_name(self, tmp_path):
        """kill(name) kills the named session."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create(name="doomed")
        killed = mgr.kill(name="doomed")
        assert killed is not None
        assert killed.name == "doomed"
        assert len(mgr.list_active()) == 0

    def test_kill_most_recent(self, tmp_path):
        """kill() without name kills the most recent session."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create(name="first")
        mgr.create(name="second")
        killed = mgr.kill()
        assert killed is not None
        assert killed.name == "second"
        active = mgr.list_active()
        assert len(active) == 1
        assert active[0].name == "first"

    def test_kill_nonexistent(self, tmp_path):
        """kill('nope') returns None for nonexistent session."""
        mgr = SessionManager(tmp_path, "us-west-2")
        assert mgr.kill(name="nope") is None

    def test_kill_all(self, tmp_path):
        """kill_all terminates all active sessions."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create()
        mgr.create()
        mgr.create()
        count = mgr.kill_all()
        assert count == 3
        assert len(mgr.list_active()) == 0

    def test_list_active_sorted(self, tmp_path):
        """list_active returns sessions sorted by most recently used."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create(name="first")
        mgr.create(name="second")
        mgr.create(name="third")
        active = mgr.list_active()
        assert len(active) == 3
        assert active[0].name == "third"  # Most recent first

    def test_persistence_across_instances(self, tmp_path):
        """Sessions persist to disk and survive new SessionManager instance."""
        mgr1 = SessionManager(tmp_path, "us-west-2")
        mgr1.create(name="persistent")
        # Create fresh instance from same directory
        mgr2 = SessionManager(tmp_path, "us-west-2")
        active = mgr2.list_active()
        assert len(active) == 1
        assert active[0].name == "persistent"

    def test_expired_cleanup_on_load(self, tmp_path):
        """Expired sessions are removed when a new SessionManager loads."""
        mgr = SessionManager(tmp_path, "us-west-2")
        mgr.create(name="will-expire")

        # Manually edit the JSON to set expires_at to the past
        sessions_file = tmp_path / "sessions.json"
        with open(sessions_file) as f:
            data = json.load(f)
        data["sessions"][0]["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=1)
        ).isoformat()
        with open(sessions_file, "w") as f:
            json.dump(data, f)

        # Reload -- expired session should be gone
        mgr2 = SessionManager(tmp_path, "us-west-2")
        assert len(mgr2.list_active()) == 0

    def test_replace_session_persists_new_id(self, tmp_path):
        """replace_session updates session_id and persists across reload."""
        mgr = SessionManager(tmp_path, "us-west-2")
        session = mgr.create(name="recoverable")
        old_id = session.session_id

        mgr.replace_session("recoverable", "new-remote-id-abc")

        # In-memory update
        assert session.session_id == "new-remote-id-abc"

        # Persisted to disk — survives reload
        mgr2 = SessionManager(tmp_path, "us-west-2")
        reloaded = mgr2.get_by_name("recoverable")
        assert reloaded is not None
        assert reloaded.session_id == "new-remote-id-abc"
        assert reloaded.session_id != old_id

    def test_replace_session_nonexistent_raises(self, tmp_path):
        """replace_session raises ValueError for unknown session name."""
        mgr = SessionManager(tmp_path, "us-west-2")
        with pytest.raises(ValueError, match="No active session"):
            mgr.replace_session("ghost", "new-id")

    def test_corrupt_file_recovery(self, tmp_path):
        """Corrupt sessions.json triggers recovery (empty list, no crash)."""
        sessions_file = tmp_path / "sessions.json"
        sessions_file.write_text("NOT VALID JSON {{{{")

        mgr = SessionManager(tmp_path, "us-west-2")
        assert len(mgr.list_active()) == 0
        # Should still be able to create new sessions
        session = mgr.create(name="fresh-start")
        assert session.name == "fresh-start"
