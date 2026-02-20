# Phase 2: Session Lifecycle - Context

**Gathered:** 2026-02-20
**Status:** Ready for planning

<domain>
## Phase Boundary

CLI commands to create, resume, kill, and list Code Interpreter sessions. Users manage sessions by friendly name without touching AWS CLI directly. Auto-resume most recent session on `exec` if one exists. Interactive shell (REPL) is Phase 3 — this phase handles session CRUD and state persistence only.

</domain>

<decisions>
## Implementation Decisions

### Session identity
- Sessions have friendly names, not raw UUIDs
- Auto-generated names use adjective-noun style ("quick-fox", "blue-wave", "calm-river") — Docker-style memorable names
- Users can override with `ci-shell start --name my-project`
- `ci-shell resume` with no argument auto-resumes the most recent active session
- `ci-shell resume my-name` resumes a specific session by friendly name

### Multi-session policy
- Users can have multiple active sessions simultaneously — no limit
- `ci-shell start` always creates a new session (even if others exist)
- `ci-shell kill` targets the most recent session by default
- `ci-shell kill my-name` kills a specific session by friendly name
- `ci-shell kill --all` terminates all sessions with confirmation prompt ("Kill N sessions? [y/N]")
- Single kill is immediate — no confirmation needed
- `ci-shell sessions` lists all active sessions (needed for picking which to resume/kill)

### Session list output
- 7 columns: Name, ID (short hash), Status, Created, Expires, Region, Last Used
- Time values are relative ("10 min ago", "5h 20m")
- Most recently used session is marked with an indicator (* or "(current)")
- Sorted by most recent first
- Expired sessions are auto-cleaned when `sessions` is run — they don't appear in the list
- Expired entries removed from local state file automatically

### Auto-create behavior
- `ci-shell exec "command"` auto-resumes the most recent active session by default
- Shows brief notice: "Resuming session quick-fox..." or "Creating session quick-fox..."
- `ci-shell exec --new "command"` forces creation of a fresh session instead of resuming
- When all sessions are expired: auto-create with notice ("No active sessions. Creating session quick-fox...")
- Commands are one-shot via `exec`; "being inside a session" interactively is Phase 3

### Claude's Discretion
- Adjective-noun word list size and selection algorithm
- Local session state file format details (JSON structure in sessions.json)
- Atomic file write strategy for session state persistence
- How to validate that a session is still alive on the API side vs just checking local TTL

</decisions>

<specifics>
## Specific Ideas

- Session experience should feel like Docker containers: start, stop, list, resume — familiar mental model
- The `exec` command should prefer resuming over creating to avoid unnecessary session proliferation
- Zero-friction path: user just runs `ci-shell exec "print('hi')"` and it handles session automatically

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 02-session-lifecycle*
*Context gathered: 2026-02-20*
