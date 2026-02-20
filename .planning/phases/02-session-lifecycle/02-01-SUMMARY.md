---
phase: 02-session-lifecycle
plan: 01
subsystem: session
tags: [session-management, uuid, atomic-write, json-persistence, name-generator]

# Dependency graph
requires:
  - phase: 01-03
    provides: "Working ci-shell exec with AWSClient, Executor, ConfigManager"
provides:
  - "SessionManager with CRUD operations (create, get, kill, list)"
  - "SessionRecord dataclass with is_expired property"
  - "Docker-style adjective-noun name generator (32x36 combinations)"
  - "Atomic JSON persistence via tempfile + os.replace"
  - "Automatic expired session cleanup on every load"
affects: [02-02, 02-03, phase-03]

# Tech tracking
tech-stack:
  added: []
  patterns: [atomic-file-write, dataclass-state-records, name-generation, auto-cleanup-on-load]

key-files:
  created:
    - src/ci_shell/session.py
  modified: []

key-decisions:
  - "Atomic writes via tempfile.mkstemp + os.replace to prevent corruption on interrupted writes"
  - "Expired and killed sessions removed from state on every _load() call for self-cleaning behavior"
  - "32 adjectives x 36 nouns = 1,152 unique name combinations with random digit fallback"
  - "get_or_create() refreshes expires_at on resume to extend session TTL on each use"

patterns-established:
  - "Atomic file write: tempfile.mkstemp(dir=parent) + os.fdopen + os.replace for corruption-safe JSON"
  - "SessionRecord dataclass with is_expired property for timezone-aware expiry checks"
  - "Auto-cleanup pattern: _cleanup_expired() called in _load() so stale data never persists"
  - "Name collision avoidance: retry loop with digit fallback for generate_name()"

requirements-completed: [SESS-01, SESS-03, SESS-04, SESS-05, SESS-07]

# Metrics
duration: 3min
completed: 2026-02-19
---

# Phase 02 Plan 01: SessionManager with CRUD, Name Generator, and Atomic Persistence Summary

**SessionManager class with create/get/kill/list operations, Docker-style adjective-noun name generator, and atomic JSON persistence via tempfile + os.replace with automatic expired session cleanup**

## Performance

- **Duration:** 3 min
- **Started:** 2026-02-19
- **Completed:** 2026-02-19
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments
- Created SessionRecord dataclass with name, session_id, region, timestamps, status, and is_expired property for timezone-aware TTL checks
- Created Docker-style name generator with 32 adjectives x 36 nouns = 1,152 combinations and random digit fallback for collision avoidance
- Created SessionManager with full CRUD: create, get_by_name, get_most_recent, get_or_create, kill, kill_all, list_active, list_all
- Implemented atomic file persistence using tempfile.mkstemp + os.replace (POSIX-atomic rename)
- Automatic expired/killed session cleanup on every load -- self-cleaning state file

## Task Commits

Each task was committed atomically:

1. **Task 1+2: SessionRecord, name generator, and SessionManager** - `a4ed901` (feat)

## Files Created/Modified
- `src/ci_shell/session.py` - SessionManager class, SessionRecord dataclass, generate_name function, atomic JSON persistence

## Decisions Made
- Combined Tasks 1 and 2 into a single commit since both tasks write to the same file
- get_or_create() refreshes both last_used_at and expires_at to extend TTL on each session use (rolling expiry, not fixed)
- Corrupt sessions.json triggers stderr warning and reset to empty list (never crashes)
- kill() removes killed sessions from the active list immediately after marking status

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- SessionManager ready for CLI subcommands (Plan 02) and tests (Plan 03)
- All CRUD operations verified: create, get_by_name, get_most_recent, get_or_create, kill, kill_all, list_active
- Persistence verified: create in one SessionManager instance, reload in another, sessions intact

## Self-Check: PASSED

- src/ci_shell/session.py verified present on disk
- Commit a4ed901 verified in git log
- Import test passes: `from ci_shell.session import SessionManager, SessionRecord, generate_name`
- CRUD round-trip verified: create -> kill -> reload -> correct count

---
*Phase: 02-session-lifecycle*
*Completed: 2026-02-19*
