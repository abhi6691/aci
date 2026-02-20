# Roadmap: ci-shell

## Overview

ci-shell transforms AWS AgentCore Code Interpreter from a low-level API into a terminal-like experience. The journey spans 5 phases: discover and configure the AgentCore direct APIs (not the agent-runtime path), build session management, create an interactive REPL with command execution, add file transfer capabilities, and polish error handling for production readiness. Each phase delivers observable user capabilities, building toward the core value: zero ceremony between wanting to run a command and seeing its output.

**Critical architectural note:** This project uses AgentCore's **direct Code Interpreter APIs** (InvokeCodeInterpreter with executeCommand/readFile tools), NOT the Bedrock agent-runtime invoke_agent path. We're building a direct shell, not an AI-mediated experience.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [ ] **Phase 1: Project Setup + API Discovery** - Install ci-shell, configure Code Interpreter connection, discover boto3 client for AgentCore
- [ ] **Phase 2: Session Lifecycle** - Create, resume, kill, and list Code Interpreter sessions
- [ ] **Phase 3: Interactive Shell + Command Execution** - Interactive REPL with command history, execute shell commands, see output
- [ ] **Phase 4: File Operations** - Upload and download files between local and Code Interpreter environments
- [ ] **Phase 5: Polish, Error Handling & Distribution** - Handle session expiry, credential errors, and network issues gracefully

## Phase Details

### Phase 1: Project Setup + API Discovery
**Goal**: User can install ci-shell and successfully invoke the AgentCore Code Interpreter API (proof that direct path works)
**Depends on**: Nothing (first phase)
**Requirements**: SETUP-01, SETUP-02, SETUP-03, SETUP-04, SETUP-05
**Success Criteria** (what must be TRUE):
  1. User can install ci-shell via `pip install ci-shell` (or pip install from local directory for v1)
  2. User can create a config file at `~/.config/ci-shell/config.json` with CI ID, region, and AWS profile
  3. User can override config via CLI flags (`--ci-id`, `--region`, `--profile`) and environment variables
  4. ci-shell can authenticate to AWS using the standard boto3 credential chain
  5. ci-shell can successfully invoke the AgentCore Code Interpreter API (boto3 client name discovered, basic executeCommand call works)
**Plans**: TBD

Plans:
- [ ] 01-01: TBD
- [ ] 01-02: TBD
- [ ] 01-03: TBD

**Phase 1 Risks:**
- Boto3 client name for AgentCore is unknown (could be `bedrock-agentcore`, `bedrock-agentcore-runtime`, or unlisted)
- API method signatures are undocumented in public boto3 docs
- May need to examine MCP server source or use AWS CLI with `--debug` to reverse-engineer API calls

### Phase 2: Session Lifecycle
**Goal**: User can create, resume, and manage Code Interpreter sessions without manual AWS CLI commands
**Depends on**: Phase 1
**Requirements**: SESS-01, SESS-02, SESS-03, SESS-04, SESS-05, SESS-06, SESS-07
**Success Criteria** (what must be TRUE):
  1. User can start a new Code Interpreter session with a single `ci-shell` command
  2. Session is automatically created on first command if none exists (no manual setup required)
  3. User can detach from a session and resume it later within the session lifespan
  4. User can explicitly kill a session to prevent reuse
  5. User can list all active sessions with their IDs, creation times, and expiry times
  6. Session state (ID, CI ID, creation time, expiry) is persisted locally in `~/.config/ci-shell/sessions.json`
  7. Expired sessions are detected and automatically cleaned up from local state
**Plans**: TBD

Plans:
- [ ] 02-01: TBD
- [ ] 02-02: TBD
- [ ] 02-03: TBD

**Phase 2 Risks:**
- Session TTL mechanics unclear (PROJECT.md says 8 hours, but agent-runtime shows configurable idle timeouts)
- Session persistence format needs to support future multi-profile use

### Phase 3: Interactive Shell + Command Execution
**Goal**: User has a terminal-like REPL where typing a command produces output, just like a local shell
**Depends on**: Phase 2
**Requirements**: EXEC-01, EXEC-02, EXEC-03, EXEC-04, EXEC-05, SHELL-01, SHELL-02, SHELL-03, SHELL-04, SHELL-05, SHELL-06
**Success Criteria** (what must be TRUE):
  1. User can launch an interactive REPL by running `ci-shell`
  2. REPL displays a command prompt (e.g., `ci-shell>`) and waits for user input
  3. User can type a shell command (e.g., `ls -la`) and see stdout output displayed in the terminal
  4. User can distinguish stderr/error output from stdout (different color or prefix)
  5. Exit codes are displayed after each command when available (e.g., `[exit: 0]`)
  6. Long-running command output streams to the terminal in real-time (not buffered until completion)
  7. Command history persists across sessions and is stored in `~/.config/ci-shell/history`
  8. User can search history with Ctrl+R (reverse incremental search)
  9. User can exit cleanly with `exit` command, Ctrl+D, or Ctrl+C twice
  10. Ctrl+C cancels current input line without exiting the shell
**Plans**: TBD

Plans:
- [ ] 03-01: TBD
- [ ] 03-02: TBD
- [ ] 03-03: TBD
- [ ] 03-04: TBD

**Phase 3 Risks:**
- InvokeCodeInterpreter response format (stdout/stderr/exit code structure) needs parsing
- Streaming output may require polling or event-based API calls
- prompt_toolkit signal handling needs careful integration with boto3 blocking calls

### Phase 4: File Operations
**Goal**: User can transfer files between local machine and Code Interpreter environment like scp
**Depends on**: Phase 3
**Requirements**: FILE-01, FILE-02, FILE-03, FILE-04
**Success Criteria** (what must be TRUE):
  1. User can upload a local file to the Code Interpreter environment (e.g., `upload ./data.csv /workspace/data.csv`)
  2. User can download a file from Code Interpreter to local machine (e.g., `download /workspace/output.txt ./output.txt`)
  3. File transfers display progress indication (percentage or progress bar)
  4. File size limits are validated before upload with clear error messages (max 10MB input, 1MB per output file)
**Plans**: TBD

Plans:
- [ ] 04-01: TBD
- [ ] 04-02: TBD

**Phase 4 Risks:**
- Files are transferred via base64 encoding (increases size by ~33%)
- Constraints: max 5 files, 10MB total input, 1MB per output file
- Need to discover if writeFile tool exists or if files are sent via session creation

### Phase 5: Polish, Error Handling & Distribution
**Goal**: ci-shell handles common failure modes gracefully and is ready for user distribution
**Depends on**: Phase 4
**Requirements**: ERR-01, ERR-02, ERR-03, ERR-04
**Success Criteria** (what must be TRUE):
  1. Session expiry is detected mid-operation and user is notified with option to auto-create a new session
  2. AWS credential errors produce actionable messages (e.g., "AWS credentials not found. Run 'aws configure' or set AWS_PROFILE.")
  3. API throttling is handled with automatic retry and exponential backoff (user sees "Retrying..." message)
  4. Network errors produce clear messages with retry guidance (e.g., "Connection failed. Check network and try again.")
  5. ci-shell is packaged and distributed via pip (uploaded to PyPI or installable via `pip install -e .`)
**Plans**: TBD

Plans:
- [ ] 05-01: TBD
- [ ] 05-02: TBD

**Phase 5 Risks:**
- Error detection may require parsing boto3 exception types (ClientError, etc.)
- Retry logic needs to distinguish transient from permanent failures

## Coverage Validation

**v1 Requirements mapped:** 31/31 (100%)

| Category | Requirements | Phase |
|----------|--------------|-------|
| Setup & Configuration | SETUP-01 through SETUP-05 (5 reqs) | Phase 1 |
| Session Lifecycle | SESS-01 through SESS-07 (7 reqs) | Phase 2 |
| Command Execution | EXEC-01 through EXEC-05 (5 reqs) | Phase 3 |
| Interactive Shell | SHELL-01 through SHELL-06 (6 reqs) | Phase 3 |
| File Operations | FILE-01 through FILE-04 (4 reqs) | Phase 4 |
| Error Handling | ERR-01 through ERR-04 (4 reqs) | Phase 5 |

**Unmapped requirements:** 0
**Orphaned requirements:** None

See REQUIREMENTS.md for detailed traceability table.

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Project Setup + API Discovery | 0/3 | Not started | - |
| 2. Session Lifecycle | 0/3 | Not started | - |
| 3. Interactive Shell + Command Execution | 0/4 | Not started | - |
| 4. File Operations | 0/2 | Not started | - |
| 5. Polish, Error Handling & Distribution | 0/2 | Not started | - |

---
*Roadmap created: 2026-02-19*
*Last updated: 2026-02-19*
