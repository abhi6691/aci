# Phase 2: Session Lifecycle - Research

**Researched:** 2026-02-19
**Domain:** Session management, local state persistence, CLI subcommand patterns, friendly name generation
**Confidence:** HIGH

## Summary

Phase 2 adds session CRUD operations to ci-shell. The API surface is well-understood from Phase 1 research: `invoke_inline_agent` accepts a `sessionId` parameter and an `idleSessionTTLInSeconds` for TTL, and sessions persist across calls with the same ID. The primary work is designing a local `SessionManager` that tracks sessions in `~/.config/ci-shell/sessions.json`, generates Docker-style friendly names, and wires up Click subcommands (`start`, `resume`, `kill`, `sessions`).

The existing codebase already has the foundational pieces: `AWSClient` with lazy boto3 client, `ConfigManager` with XDG-compliant paths, `Executor` with `invoke_inline_agent` parsing, and a Click CLI group with `exec` and `info` commands. Phase 2 extends this by adding a `SessionManager` class and four new CLI subcommands.

**Primary recommendation:** Build a `SessionManager` class that handles session CRUD with atomic JSON file writes, Docker-style name generation, and automatic expiry cleanup. Wire to Click subcommands that delegate to SessionManager.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Sessions have friendly names, not raw UUIDs
- Auto-generated names use adjective-noun style ("quick-fox", "blue-wave", "calm-river") -- Docker-style memorable names
- Users can override with `ci-shell start --name my-project`
- `ci-shell resume` with no argument auto-resumes the most recent active session
- `ci-shell resume my-name` resumes a specific session by friendly name
- Users can have multiple active sessions simultaneously -- no limit
- `ci-shell start` always creates a new session (even if others exist)
- `ci-shell kill` targets the most recent session by default
- `ci-shell kill my-name` kills a specific session by friendly name
- `ci-shell kill --all` terminates all sessions with confirmation prompt ("Kill N sessions? [y/N]")
- Single kill is immediate -- no confirmation needed
- `ci-shell sessions` lists all active sessions
- Session list: 7 columns (Name, ID short hash, Status, Created, Expires, Region, Last Used)
- Time values are relative ("10 min ago", "5h 20m")
- Most recently used session marked with indicator (* or "(current)")
- Sorted by most recent first
- Expired sessions are auto-cleaned when `sessions` is run -- they don't appear in the list
- Expired entries removed from local state file automatically
- `ci-shell exec "command"` auto-resumes the most recent active session by default
- Shows brief notice: "Resuming session quick-fox..." or "Creating session quick-fox..."
- `ci-shell exec --new "command"` forces creation of a fresh session instead of resuming
- When all sessions are expired: auto-create with notice
- Commands are one-shot via `exec`; interactive REPL is Phase 3

### Claude's Discretion
- Adjective-noun word list size and selection algorithm
- Local session state file format details (JSON structure in sessions.json)
- Atomic file write strategy for session state persistence
- How to validate that a session is still alive on the API side vs just checking local TTL

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SESS-01 | User can start a new Code Interpreter session with a single command | SessionManager.create() + `start` CLI subcommand |
| SESS-02 | Session is automatically created on first command if none exists | Auto-create logic in `exec` subcommand with notice |
| SESS-03 | User can suspend a session (detach) and resume it later | SessionManager.get_session() + `resume` subcommand; sessions persist via sessionId |
| SESS-04 | User can explicitly kill a session | SessionManager.kill() + `kill` subcommand with --all flag |
| SESS-05 | Session state persisted locally for resume | sessions.json with atomic writes in XDG config dir |
| SESS-06 | User can list active sessions | `sessions` subcommand with 7-column table output |
| SESS-07 | Expired sessions are detected and cleaned up automatically | TTL check on every SessionManager access, cleanup on `sessions` list |
</phase_requirements>

## Standard Stack

### Core (already in project)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| click | 8.x | CLI subcommands | Already used; @click.group() supports adding subcommands |
| boto3 | latest | AWS API | Already used; invoke_inline_agent for session-aware calls |
| pathlib | stdlib | File path handling | Already used; XDG-compliant paths |

### New for Phase 2

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| (none) | - | - | No new dependencies needed for Phase 2 |

All Phase 2 functionality can be built with stdlib + existing dependencies. Friendly name generation uses a hardcoded word list (no external dependency). Atomic file writes use `tempfile` + `os.replace` (stdlib). Relative time formatting uses `datetime` arithmetic (stdlib). Table formatting uses simple string formatting or click.echo (no `rich` needed yet -- that is Phase 3+).

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Custom name generator | names, coolname, docker-names | External dependency for ~20 lines of code; not worth it |
| Manual table formatting | rich.table, tabulate | Dependency for one command; defer to Phase 3 when rich is needed for REPL |
| json stdlib | pydantic | Type safety but heavy dependency for a simple JSON file |
| tempfile + os.replace | filelock | External lock for multi-process safety; overkill for single-CLI tool |

## Architecture Patterns

### Recommended Module Structure

```
src/ci_shell/
├── __init__.py          # Existing
├── cli.py               # Existing -- add start, resume, kill, sessions subcommands
├── config.py            # Existing -- reuse get_config_dir()
├── client.py            # Existing -- reuse AWSClient
├── executor.py          # Existing -- modify to accept SessionManager
├── session.py           # NEW -- SessionManager, SessionRecord, NameGenerator
└── py.typed             # Existing
```

### Pattern 1: SessionManager with Atomic State Persistence

**What:** A class that manages session CRUD operations, persists state to `sessions.json`, and validates sessions against local TTL.

**When to use:** Any operation that creates, reads, updates, or deletes sessions.

**Example:**

```python
import json
import os
import tempfile
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

@dataclass
class SessionRecord:
    """A single session entry in sessions.json."""
    name: str                    # Friendly name (e.g., "quick-fox")
    session_id: str              # UUID for invoke_inline_agent
    region: str                  # AWS region
    created_at: str              # ISO 8601 timestamp
    expires_at: str              # ISO 8601 timestamp
    last_used_at: str            # ISO 8601 timestamp
    status: str = "active"       # active | expired | killed

class SessionManager:
    """Manages session lifecycle with local state persistence."""

    DEFAULT_TTL_SECONDS = 3600  # 1 hour default

    def __init__(self, config_dir: Path, region: str):
        self.sessions_file = config_dir / "sessions.json"
        self.region = region
        self._sessions: list[SessionRecord] = []
        self._load()

    def _load(self) -> None:
        """Load sessions from disk, auto-clean expired."""
        if not self.sessions_file.exists():
            self._sessions = []
            return
        with open(self.sessions_file) as f:
            data = json.load(f)
        self._sessions = [SessionRecord(**s) for s in data.get("sessions", [])]
        self._cleanup_expired()

    def _save(self) -> None:
        """Atomic write: write to temp file, then os.replace."""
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
            os.unlink(tmp_path)
            raise

    def _cleanup_expired(self) -> None:
        """Remove expired sessions from local state."""
        now = datetime.now(timezone.utc)
        before = len(self._sessions)
        self._sessions = [
            s for s in self._sessions
            if s.status != "expired" and (
                s.status == "killed" or
                datetime.fromisoformat(s.expires_at) > now
            )
        ]
        # Also remove killed sessions (they are terminal)
        self._sessions = [s for s in self._sessions if s.status == "active"]
        if len(self._sessions) != before:
            self._save()
```

**Source:** Python stdlib tempfile + os.replace pattern (atomic rename on POSIX)
**Confidence:** HIGH

### Pattern 2: Docker-Style Friendly Name Generator

**What:** Generate memorable adjective-noun names like Docker containers.

**When to use:** Default name for `ci-shell start` when user doesn't provide `--name`.

**Example:**

```python
import random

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

def generate_name(existing_names: set[str] | None = None) -> str:
    """Generate a unique adjective-noun name."""
    existing = existing_names or set()
    for _ in range(100):  # Avoid infinite loop
        name = f"{random.choice(_ADJECTIVES)}-{random.choice(_NOUNS)}"
        if name not in existing:
            return name
    # Fallback: append random digits
    return f"{random.choice(_ADJECTIVES)}-{random.choice(_NOUNS)}-{random.randint(10, 99)}"
```

**Design:** 32 adjectives x 36 nouns = 1,152 unique combinations. Given max ~25 concurrent sessions per account, collision probability is negligible. The word lists use short, common English words for easy typing and reading.

**Source:** Docker container naming convention (moby/moby namesgenerator)
**Confidence:** HIGH

### Pattern 3: Click Subcommand Registration

**What:** Add `start`, `resume`, `kill`, `sessions` as subcommands to the existing Click group.

**When to use:** Extending the CLI with new commands.

**Example:**

```python
# In cli.py -- existing @click.group() already supports this

@main.command()
@click.option("--name", default=None, help="Session name (auto-generated if omitted)")
@click.pass_context
def start(ctx: click.Context, name: Optional[str]) -> None:
    """Start a new Code Interpreter session."""
    cfg = ctx.obj["config"]
    mgr = SessionManager(config_dir=get_config_dir(), region=cfg.region)
    session = mgr.create(name=name)
    click.echo(f"Session '{session.name}' created (ID: {session.session_id[:8]})")

@main.command()
@click.argument("name", required=False)
@click.pass_context
def resume(ctx: click.Context, name: Optional[str]) -> None:
    """Resume an existing session."""
    # ...

@main.command()
@click.argument("name", required=False)
@click.option("--all", "kill_all", is_flag=True, help="Kill all sessions")
@click.pass_context
def kill(ctx: click.Context, name: Optional[str], kill_all: bool) -> None:
    """Kill a session."""
    # ...

@main.command()
@click.pass_context
def sessions(ctx: click.Context) -> None:
    """List active sessions."""
    # ...
```

**Source:** Click documentation (Commands and Groups)
**Confidence:** HIGH

### Pattern 4: Relative Time Formatting

**What:** Display times as "5 min ago", "2h 30m", "3d" instead of ISO timestamps.

**When to use:** `ci-shell sessions` output.

**Example:**

```python
from datetime import datetime, timezone

def relative_time(dt: datetime) -> str:
    """Format a datetime as relative time from now."""
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    seconds = int(delta.total_seconds())

    if seconds < 0:
        return "just now"
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    remaining_min = minutes % 60
    if hours < 24:
        if remaining_min:
            return f"{hours}h {remaining_min}m ago"
        return f"{hours}h ago"
    days = hours // 24
    return f"{days}d ago"


def format_duration(seconds: int) -> str:
    """Format seconds as duration (e.g., '5h 20m')."""
    if seconds < 60:
        return f"{seconds}s"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m"
    hours = minutes // 60
    remaining_min = minutes % 60
    if remaining_min:
        return f"{hours}h {remaining_min}m"
    return f"{hours}h"
```

**Source:** Standard time formatting patterns (Docker, kubectl, gh CLI all use similar)
**Confidence:** HIGH

### Anti-Patterns to Avoid

- **Don't use a database (SQLite, etc.):** A single JSON file is appropriate for <100 session records. SQLite adds complexity without benefit.
- **Don't store AWS session tokens:** Only store session ID, name, timestamps. The boto3 credential chain handles auth separately.
- **Don't validate sessions against API on every operation:** Local TTL check is sufficient for listing. Only validate on resume (when the session is actually used).
- **Don't use `open()` directly for writes:** Always use atomic write (tempfile + os.replace) to prevent corruption from interrupted writes or concurrent CLI invocations.
- **Don't use global mutable state:** SessionManager instances load from disk on init and save after mutations. No singletons or module-level state.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| UUID generation | Custom ID scheme | `uuid.uuid4()` | Standard, guaranteed unique, accepted by API |
| Atomic file writes | Manual rename dance | `tempfile.mkstemp` + `os.replace` | POSIX-atomic, handles edge cases |
| Timezone handling | Manual UTC offset | `datetime.now(timezone.utc)` | Correct, no ambiguity |
| ISO timestamp parsing | strptime patterns | `datetime.fromisoformat()` | Python 3.7+, handles timezone offsets |
| Click confirmation | Manual input() | `click.confirm()` | Consistent with Click ecosystem, handles Ctrl+C |

**Key insight:** Session management is mostly local state management with a thin API layer. Keep it simple -- a JSON file, a dataclass, and atomic writes cover all requirements.

## Common Pitfalls

### Pitfall 1: Non-Atomic Session State Writes

**What goes wrong:** Corrupted sessions.json when a write is interrupted (Ctrl+C, crash, power loss).

**Why it happens:** Using `open(path, 'w')` which truncates the file before writing. If interrupted after truncation but before write completes, the file is empty or partial.

**How to avoid:** Write to a temporary file in the same directory, then `os.replace()` atomically. On POSIX systems, `os.replace()` is an atomic rename.

**Warning signs:** Empty sessions.json, JSON decode errors on load, lost sessions.

### Pitfall 2: Timezone-Naive Datetime Comparisons

**What goes wrong:** Expiry checks fail or give wrong results when comparing timezone-aware and naive datetimes.

**Why it happens:** `datetime.now()` returns a naive datetime (no timezone). Comparing with ISO-format timestamps that include timezone info raises TypeError or gives wrong results.

**How to avoid:** Always use `datetime.now(timezone.utc)` and store timestamps in ISO 8601 with timezone. Use `datetime.fromisoformat()` for parsing (Python 3.7+).

**Warning signs:** TypeError on datetime comparison, sessions expiring too early or too late.

### Pitfall 3: Session ID vs Session Name Confusion

**What goes wrong:** Using the friendly name as the API session ID, or vice versa.

**Why it happens:** Two different identifiers for the same session -- easy to mix up.

**How to avoid:** Clear naming: `name` is the friendly name (user-facing), `session_id` is the UUID (API-facing). SessionManager maps between them. API calls always use `session_id`.

**Warning signs:** API errors about invalid session ID format, sessions not resuming correctly.

### Pitfall 4: Race Condition with Multiple CLI Invocations

**What goes wrong:** Two simultaneous `ci-shell exec` calls both create a new session because both read the same (empty) sessions.json.

**Why it happens:** No file locking on sessions.json.

**How to avoid:** Atomic writes via `os.replace()` prevent corruption but not races. For v1, this is acceptable -- the worst case is two sessions created instead of one. Document as a known limitation. File locking (e.g., `filelock`) can be added later if needed.

**Warning signs:** Duplicate sessions appearing in `ci-shell sessions`.

### Pitfall 5: Not Cleaning Up Expired Sessions

**What goes wrong:** sessions.json grows indefinitely with stale entries.

**Why it happens:** Only checking expiry on resume, not on load/save.

**How to avoid:** Clean expired sessions on every `_load()` call. This ensures `sessions` listing is always fresh and the file stays small.

**Warning signs:** Long `sessions` output, sessions showing expired status.

## Code Examples

### SessionManager.create()

```python
def create(self, name: Optional[str] = None) -> SessionRecord:
    """Create a new session with friendly name and UUID."""
    existing_names = {s.name for s in self._sessions}
    session_name = name or generate_name(existing_names)

    if name and name in existing_names:
        raise ValueError(f"Session name '{name}' already exists")

    now = datetime.now(timezone.utc)
    session = SessionRecord(
        name=session_name,
        session_id=str(uuid.uuid4()),
        region=self.region,
        created_at=now.isoformat(),
        expires_at=(now + timedelta(seconds=self.DEFAULT_TTL_SECONDS)).isoformat(),
        last_used_at=now.isoformat(),
        status="active",
    )
    self._sessions.append(session)
    self._save()
    return session
```

### Auto-Resume Logic for `exec`

```python
def get_or_create_session(self, force_new: bool = False) -> tuple[SessionRecord, bool]:
    """Get the most recent active session, or create one.

    Returns (session, created) where created is True if a new session was made.
    """
    if not force_new:
        active = self.list_active()
        if active:
            session = active[0]  # Most recent first
            session.last_used_at = datetime.now(timezone.utc).isoformat()
            self._save()
            return session, False

    session = self.create()
    return session, True
```

### Table Formatting for `sessions`

```python
def format_sessions_table(sessions: list[SessionRecord]) -> str:
    """Format sessions as aligned table with 7 columns."""
    if not sessions:
        return "No active sessions."

    headers = ["Name", "ID", "Status", "Created", "Expires", "Region", "Last Used"]
    rows = []
    for i, s in enumerate(sessions):
        created = datetime.fromisoformat(s.created_at)
        expires = datetime.fromisoformat(s.expires_at)
        last_used = datetime.fromisoformat(s.last_used_at)

        name_display = f"* {s.name}" if i == 0 else f"  {s.name}"
        rows.append([
            name_display,
            s.session_id[:8],
            s.status,
            relative_time(created),
            relative_time(expires) if s.status == "active" else "-",
            s.region,
            relative_time(last_used),
        ])

    # Calculate column widths
    widths = [max(len(h), max(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    fmt = "  ".join(f"{{:<{w}}}" for w in widths)

    lines = [fmt.format(*headers)]
    lines.append("  ".join("-" * w for w in widths))
    for row in rows:
        lines.append(fmt.format(*row))
    return "\n".join(lines)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `open() + write()` | `tempfile + os.replace` | Always recommended | Prevents file corruption |
| `datetime.utcnow()` | `datetime.now(timezone.utc)` | Python 3.12 deprecated utcnow() | Correct timezone handling |
| Manual ISO parsing | `datetime.fromisoformat()` | Python 3.7+ | Handles timezone offsets natively |
| `json.dumps` + manual write | `json.dump` to file object | Always available | Streaming write, less memory |

**Deprecated/outdated:**
- `datetime.utcnow()`: Deprecated in Python 3.12, returns naive datetime
- Manual timestamp formatting: Use `.isoformat()` and `.fromisoformat()` instead

## Open Questions

### 1. Session TTL Refresh Behavior

**What we know:** `idleSessionTTLInSeconds` can be set on `invoke_inline_agent` calls. Default appears to be 3600s (1 hour).

**What's unclear:** Does each `invoke_inline_agent` call with the same `sessionId` reset the idle timer? Or is the TTL fixed from creation time?

**Recommendation:** Assume TTL resets on each invocation (most common pattern). Store a local `expires_at` based on last_used_at + TTL. Update `last_used_at` and `expires_at` on every successful invocation. If the API rejects a session, catch the error and auto-create a new one.

### 2. API-Side Session Validation

**What we know:** We can try `invoke_inline_agent` with a session ID and see if it works. There is no lightweight "ping" or "check session" API.

**What's unclear:** Whether there are specific error codes for expired vs. invalid session IDs.

**Recommendation:** For `resume`, do optimistic local TTL check. If the user calls `exec` and the session has expired API-side, catch the error, clean up local state, and auto-create a new session with a notice.

### 3. Maximum Concurrent Sessions

**What we know:** Phase 1 research says max 25 concurrent sessions per AWS account.

**What's unclear:** Whether this limit is per-account, per-region, or per-identity.

**Recommendation:** Don't enforce a local limit. If the API returns an error about too many sessions, surface it clearly. Users can use `ci-shell kill --all` to clean up.

## Sources

### Primary (HIGH confidence)

- Phase 1 Research (01-RESEARCH.md) -- API surface, session management APIs, boto3 patterns
- Phase 1 codebase -- AWSClient, ConfigManager, Executor, CLI structure (all verified working)
- Python stdlib documentation -- tempfile, os.replace, datetime, json
- Click documentation -- Groups, subcommands, confirm(), echo()

### Secondary (MEDIUM confidence)

- Docker container naming convention (moby/moby namesgenerator) -- inspiration for name generator
- XDG Base Directory Specification -- sessions.json in config dir

### Tertiary (LOW confidence)

- Session TTL refresh behavior -- assumed from common patterns, needs empirical validation
- API error codes for expired sessions -- needs testing

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- no new dependencies, all stdlib + existing
- Architecture: HIGH -- straightforward CRUD with local state, well-understood patterns
- Session API: HIGH -- API surface confirmed in Phase 1, session IDs tested
- Name generation: HIGH -- simple algorithm, Docker-proven pattern
- TTL mechanics: MEDIUM -- local logic is solid, API-side behavior assumed

**Research date:** 2026-02-19
**Valid until:** 60 days (stable technologies, API surface unlikely to change)
