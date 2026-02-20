# Roadmap: ci-shell

**Created:** 2026-02-19
**Depth:** standard (5 phases)
**Coverage:** 31/31 v1 requirements mapped

## Milestone 1: v1 Release

### Phase 1: Project Setup + API Discovery

**Goal:** User can `pip install ci-shell` and the tool can successfully authenticate and invoke AgentCore Code Interpreter APIs.

**Requirements:** SETUP-01, SETUP-02, SETUP-03, SETUP-04, SETUP-05

**Delivers:**
- Python package structure (pyproject.toml, src layout)
- `ci-shell` CLI entry point via Click
- Config file loading from `~/.config/ci-shell/config.json`
- CLI flag overrides (`--ci-id`, `--region`, `--profile`)
- Environment variable overrides (`CI_SHELL_CI_ID`, `AWS_PROFILE`, `AWS_REGION`)
- boto3 credential chain integration
- API discovery: validate boto3 client name, method signatures, available tools
- Proof-of-concept: `ci-shell exec "ls -la"` executes a command and prints output

**Success Criteria:**
1. `pip install -e .` installs ci-shell with `ci-shell` command available
2. `ci-shell --help` shows available commands and options
3. Config file is loaded and merged with CLI flags and env vars
4. boto3 authenticates successfully using standard credential chain
5. A single command can be sent to Code Interpreter and output displayed

**Key Risks:**
- boto3 client name for AgentCore Code Interpreter is unknown (must discover)
- API method signatures are undocumented in public docs
- Tool enumeration (beyond executeCommand, readFile) needs validation

**Research Flag:** HIGH — API discovery is the primary objective of this phase

**Plans:** 3 plans

Plans:
- [x] 01-01-PLAN.md — Package scaffolding + ConfigManager with 3-layer precedence
- [x] 01-02-PLAN.md — AWSClient + Executor with invoke_inline_agent and EventStream parsing
- [x] 01-03-PLAN.md — Wire exec subcommand and end-to-end API validation

---

### Phase 2: Session Lifecycle

**Goal:** User can create, resume, and kill Code Interpreter sessions without touching AWS CLI directly.

**Requirements:** SESS-01, SESS-02, SESS-03, SESS-04, SESS-05, SESS-06, SESS-07

**Depends on:** Phase 1 (boto3 client and config working)

**Delivers:**
- `ci-shell start` — create new session on configured Code Interpreter
- `ci-shell resume` — reconnect to existing session (if within lifespan)
- `ci-shell kill` — terminate session permanently
- `ci-shell sessions` — list active sessions with status, age, expiry
- Auto-create session on first command if none exists
- Local session state in `~/.config/ci-shell/sessions.json`
- Automatic detection and cleanup of expired sessions

**Success Criteria:**
1. `ci-shell start` creates a session and prints session ID
2. `ci-shell sessions` lists sessions with created time, expiry, status
3. After detaching, `ci-shell resume` reconnects to the same session
4. `ci-shell kill` terminates session; subsequent resume fails gracefully
5. Expired sessions are detected and removed from local state
6. First command auto-creates session if none exists

**Key Risks:**
- Session TTL mechanics may differ from expectations (8 hours vs idle timeout)
- Session state persistence needs atomic file writes to avoid corruption

**Research Flag:** LOW — standard patterns, API surface known from Phase 1

**Plans:** 3/3 plans complete

Plans:
- [ ] 02-01-PLAN.md — SessionManager with CRUD operations, name generator, and atomic persistence
- [ ] 02-02-PLAN.md — CLI subcommands (start, resume, kill, sessions) + exec auto-resume
- [ ] 02-03-PLAN.md — Unit tests for SessionManager + CLI integration tests

---

### Phase 3: Interactive Shell + Command Execution

**Goal:** User has a terminal-like REPL where typing commands produces output — the core experience.

**Requirements:** EXEC-01, EXEC-02, EXEC-03, EXEC-04, EXEC-05, SHELL-01, SHELL-02, SHELL-03, SHELL-04, SHELL-05, SHELL-06

**Depends on:** Phase 2 (session management working)

**Delivers:**
- `ci-shell` (no args) launches interactive REPL
- Command prompt (`ci-shell>`) with prompt_toolkit
- Commands sent via `executeCommand` tool through `InvokeCodeInterpreter`
- stdout displayed directly, stderr/errors distinguished (color or prefix)
- Exit code displayed when available
- Streaming output for long-running commands
- Persistent command history in `~/.config/ci-shell/history`
- Ctrl+R for reverse history search
- Ctrl+C cancels current input, Ctrl+D or `exit` closes shell
- Clean shutdown (session suspend, not kill, on exit)

**Success Criteria:**
1. Running `ci-shell` drops into interactive prompt
2. Typing `ls -la` shows directory listing from CI environment
3. Errors are visually distinct from normal output
4. `echo $?` (or equivalent) shows last exit code
5. Long-running command (`sleep 5 && echo done`) shows output as it arrives
6. Closing and reopening shell preserves command history
7. Ctrl+R searches through history
8. Ctrl+C during typing clears the line; double Ctrl+C exits
9. Exiting suspends (not kills) the session

**Key Risks:**
- Output streaming depends on API response format (may be synchronous)
- Exit code availability depends on what executeCommand returns
- Distinguishing stdout/stderr depends on response structure

**Research Flag:** MEDIUM — prompt_toolkit patterns are standard, but response format shapes output handling

**Plans:** 4 plans

Plans:
- [x] 03-01-PLAN.md — API refactor: bedrock-agentcore client, session management, exec wiring
- [x] 03-02-PLAN.md — Output formatting (stdout/stderr/timeout coloring) + multi-line input detection
- [x] 03-03-PLAN.md — Interactive REPL with prompt_toolkit, command routing, async polling
- [x] 03-04-PLAN.md — Tests for AgentCoreClient, OutputFormatter, multi-line, REPL routing

---

### Phase 4: File Operations

**Goal:** User can transfer files between local machine and Code Interpreter environment, like scp.

**Requirements:** FILE-01, FILE-02, FILE-03, FILE-04

**Depends on:** Phase 3 (command execution and shell working)

**Delivers:**
- `upload <local-path> [remote-path]` shell command (in REPL)
- `download <remote-path> [local-path]` shell command (in REPL)
- `ci-shell upload <local> [remote-path]` CLI command (non-interactive)
- `ci-shell download <remote-path> [local-path]` CLI command (non-interactive)
- Progress bars for transfers (via click.progressbar)
- File size validation before upload (75MB limit accounting for base64 overhead)
- Base64 encoding/decoding handled transparently for binary files
- Glob/wildcard pattern support for batch uploads

**Success Criteria:**
1. `ci-shell upload ./data.csv` uploads file to CI
2. Inside REPL: `upload ./script.py` sends file to CI workspace
3. `ci-shell download results.csv ./results.csv` downloads to local
4. Progress bar shows during transfer
5. Attempting to upload a file exceeding limit fails with clear size message
6. Downloaded files match original content (no corruption)

**Key Risks:**
- readFiles response format for binary files needs runtime validation
- File path resolution in CI sandbox (relative paths resolve to CI CWD)
- Base64 overhead constrains binary file limit to ~75MB

**Research Flag:** MEDIUM — completed, see 04-RESEARCH.md

**Plans:** 3/3 plans complete

Plans:
- [x] 04-01-PLAN.md — FileTransferManager + AgentCoreClient file methods (core logic)
- [x] 04-02-PLAN.md — CLI upload/download subcommands + REPL command routing
- [x] 04-03-PLAN.md — Unit tests for FileTransferManager + CLI integration tests

---

### Phase 5: Polish, Error Handling & Distribution

**Goal:** ci-shell handles failure modes gracefully and is ready for team distribution.

**Requirements:** ERR-01, ERR-02, ERR-03, ERR-04

**Depends on:** Phase 4 (all features implemented)

**Delivers:**
- Session expiry detection with auto-create option
- Actionable credential error messages ("AWS credentials not found. Run 'aws configure' or set AWS_PROFILE")
- Automatic retry with exponential backoff for throttling (429)
- Network error handling with clear messages
- Exit codes for automation (0=success, 1=user error, 2=system error)
- PyPI-ready package (pyproject.toml metadata, README)
- `pip install ci-shell` works from PyPI

**Success Criteria:**
1. Session expiry mid-command shows message and offers to create new session
2. Running without AWS credentials shows actionable error (not raw boto3 traceback)
3. Rapid commands hitting rate limit are retried automatically with backoff
4. Network disconnect shows "Connection lost. Check network and retry."
5. `pip install ci-shell` installs from PyPI successfully
6. `ci-shell --version` shows correct version

**Key Risks:**
- Edge cases in session expiry (mid-command, mid-file-transfer)
- PyPI name availability

**Research Flag:** LOW — standard patterns for all deliverables

---

## Coverage Validation

| Phase | Requirements | Count |
|-------|-------------|-------|
| Phase 1 | SETUP-01, SETUP-02, SETUP-03, SETUP-04, SETUP-05 | 5 |
| Phase 2 | SESS-01, SESS-02, SESS-03, SESS-04, SESS-05, SESS-06, SESS-07 | 7 |
| Phase 3 | EXEC-01, EXEC-02, EXEC-03, EXEC-04, EXEC-05, SHELL-01, SHELL-02, SHELL-03, SHELL-04, SHELL-05, SHELL-06 | 11 |
| Phase 4 | FILE-01, FILE-02, FILE-03, FILE-04 | 4 |
| Phase 5 | ERR-01, ERR-02, ERR-03, ERR-04 | 4 |
| **Total** | | **31** |

**Unmapped v1 requirements:** 0

---
*Roadmap created: 2026-02-19*
*Last updated: 2026-02-20 after Phase 4 completion*
