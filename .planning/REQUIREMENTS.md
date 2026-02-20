# Requirements: ci-shell

**Defined:** 2026-02-19
**Core Value:** Typing a command into ci-shell and seeing the output should feel identical to typing it into a local terminal. Zero ceremony between "I want to run something" and running it.

## v1 Requirements

### Setup & Configuration

- [ ] **SETUP-01**: User can install ci-shell via `pip install`
- [ ] **SETUP-02**: User can configure Code Interpreter ID, AWS region, and AWS profile via config file (`~/.config/ci-shell/config.json`)
- [ ] **SETUP-03**: User can override config via CLI flags (`--ci-id`, `--region`, `--profile`)
- [ ] **SETUP-04**: User can override config via environment variables (`CI_SHELL_CI_ID`, `AWS_PROFILE`, `AWS_REGION`)
- [ ] **SETUP-05**: Tool uses standard boto3 credential chain (env vars, ~/.aws/credentials, SSO, IAM roles)

### Session Lifecycle

- [x] **SESS-01**: User can start a new Code Interpreter session with a single command
- [x] **SESS-02**: Session is automatically created on first command if none exists
- [x] **SESS-03**: User can suspend a session (detach) and resume it later within the session lifespan
- [x] **SESS-04**: User can explicitly kill a session (no reuse)
- [x] **SESS-05**: Session state (ID, CI ID, created time, expiry) is persisted locally for resume
- [x] **SESS-06**: User can list active sessions
- [x] **SESS-07**: Expired sessions are detected and cleaned up automatically

### Command Execution

- [ ] **EXEC-01**: User can type a shell command and see stdout output, like a local terminal
- [ ] **EXEC-02**: User can see stderr/error output clearly distinguished from stdout
- [ ] **EXEC-03**: Commands are executed via AgentCore `executeCommand` tool through `InvokeCodeInterpreter`
- [ ] **EXEC-04**: Exit codes are surfaced when available
- [ ] **EXEC-05**: Long-running command output streams to the terminal (not buffered until completion)

### Interactive Shell

- [ ] **SHELL-01**: User can launch an interactive REPL with `ci-shell` command
- [ ] **SHELL-02**: Shell provides a command prompt (e.g., `ci-shell>`)
- [ ] **SHELL-03**: Command history persists across sessions (stored in `~/.config/ci-shell/history`)
- [ ] **SHELL-04**: User can search history with Ctrl+R (reverse incremental search)
- [ ] **SHELL-05**: User can exit cleanly with `exit`, Ctrl+D, or Ctrl+C twice
- [ ] **SHELL-06**: Ctrl+C cancels current input (does not exit shell)

### File Operations

- [x] **FILE-01**: User can upload a local file to the Code Interpreter environment
- [x] **FILE-02**: User can download a file from the Code Interpreter environment to local machine
- [x] **FILE-03**: File transfers show progress indication
- [x] **FILE-04**: File size limits are validated before upload (with clear error message)

### Error Handling

- [ ] **ERR-01**: Session expiry is detected and user is notified with option to auto-create new session
- [ ] **ERR-02**: AWS credential errors produce actionable messages (e.g., "Run 'aws configure'")
- [ ] **ERR-03**: API throttling is handled with automatic retry and backoff
- [ ] **ERR-04**: Network errors produce clear messages with retry guidance

## v2 Requirements

### Advanced Shell

- **ASHELL-01**: Tab completion for commands and file paths
- **ASHELL-02**: Syntax highlighting for code input
- **ASHELL-03**: Fish-style auto-suggestions from history
- **ASHELL-04**: Multi-line code editing with vi/emacs key bindings

### Multiple Profiles

- **MPROF-01**: User can define multiple named profiles (dev, prod)
- **MPROF-02**: User can switch profiles within a session

### Advanced File Operations

- **AFILE-01**: User can list files in the Code Interpreter workspace
- **AFILE-02**: Batch upload with glob patterns
- **AFILE-03**: S3 URI support for large files (bypass inline size limit)

### Distribution

- **DIST-01**: Homebrew formula for macOS/Linux installation
- **DIST-02**: Standalone binary via PyInstaller (no Python required)

## Out of Scope

| Feature | Reason |
|---------|--------|
| GUI or web interface | Terminal-only tool per PROJECT.md |
| Multi-session multiplexing (tmux-style) | One session per shell instance; complexity not justified for v1 |
| AI-mediated code execution (invoke_agent path) | We use direct AgentCore APIs for shell-like experience, not agent orchestration |
| Modifying Code Interpreter itself | We wrap existing APIs, not extend them |
| Windows support | Target macOS/Linux first; Python abstracts most differences but untested |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| SETUP-01 | Phase 1 | Pending |
| SETUP-02 | Phase 1 | Pending |
| SETUP-03 | Phase 1 | Pending |
| SETUP-04 | Phase 1 | Pending |
| SETUP-05 | Phase 1 | Pending |
| SESS-01 | Phase 2 | Complete |
| SESS-02 | Phase 2 | Complete |
| SESS-03 | Phase 2 | Complete |
| SESS-04 | Phase 2 | Complete |
| SESS-05 | Phase 2 | Complete |
| SESS-06 | Phase 2 | Complete |
| SESS-07 | Phase 2 | Complete |
| EXEC-01 | Phase 3 | Pending |
| EXEC-02 | Phase 3 | Pending |
| EXEC-03 | Phase 3 | Pending |
| EXEC-04 | Phase 3 | Pending |
| EXEC-05 | Phase 3 | Pending |
| SHELL-01 | Phase 3 | Pending |
| SHELL-02 | Phase 3 | Pending |
| SHELL-03 | Phase 3 | Pending |
| SHELL-04 | Phase 3 | Pending |
| SHELL-05 | Phase 3 | Pending |
| SHELL-06 | Phase 3 | Pending |
| FILE-01 | Phase 4 | Complete |
| FILE-02 | Phase 4 | Complete |
| FILE-03 | Phase 4 | Complete |
| FILE-04 | Phase 4 | Complete |
| ERR-01 | Phase 5 | Pending |
| ERR-02 | Phase 5 | Pending |
| ERR-03 | Phase 5 | Pending |
| ERR-04 | Phase 5 | Pending |

**Coverage:**
- v1 requirements: 31 total
- Mapped to phases: 31
- Unmapped: 0

---
*Requirements defined: 2026-02-19*
*Last updated: 2026-02-19 (roadmap created, all requirements mapped)*
