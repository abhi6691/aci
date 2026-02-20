# Requirements: ci-shell

**Defined:** 2026-02-19
**Core Value:** Zero ceremony between "I want to run something" on Code Interpreter and running it.

## v1 Requirements

### Command Execution

- [ ] **EXEC-01**: User can type a shell command and see stdout/stderr output, like a local terminal
- [ ] **EXEC-02**: User gets a persistent interactive prompt (type → output → type more)
- [ ] **EXEC-03**: Command history persists across ci-shell sessions (arrow keys, Ctrl+R search)
- [ ] **EXEC-04**: Ctrl+C cancels current input, Ctrl+D exits the shell
- [ ] **EXEC-05**: Exit codes are displayed or detectable for failed commands

### Session Lifecycle

- [ ] **SESS-01**: Session is auto-created when user launches ci-shell (no manual setup)
- [ ] **SESS-02**: User can suspend a session (exit shell, session stays alive on CI)
- [ ] **SESS-03**: User can resume a suspended session within its 8-hour lifespan
- [ ] **SESS-04**: User can explicitly kill a session (no reuse, resources freed)
- [ ] **SESS-05**: Expired sessions are detected and user is informed cleanly

### File Transfer

- [ ] **FILE-01**: User can push a local file into the CI environment
- [ ] **FILE-02**: User can pull a file from CI to the local machine
- [ ] **FILE-03**: Progress indication shown during file transfer
- [ ] **FILE-04**: User can list files in the CI environment

### Configuration

- [ ] **CONF-01**: User can specify Code Interpreter ID (CLI flag, env var, or config file)
- [ ] **CONF-02**: User can specify AWS region and profile
- [ ] **CONF-03**: Configuration persists in a config file (~/.config/ci-shell/)
- [ ] **CONF-04**: CLI flags override config file values

### API Integration

- [ ] **API-01**: Tool wraps AgentCore Code Interpreter APIs via boto3
- [ ] **API-02**: All available invoke tools (executeCommand, readFile, etc.) are discovered and usable
- [ ] **API-03**: AWS credential chain is used (profiles, SSO, env vars) — no credential storage
- [ ] **API-04**: API errors produce actionable user-facing messages (not raw stack traces)

## v2 Requirements

### Enhanced Shell Experience

- **ESHELL-01**: Tab completion for file paths and common commands
- **ESHELL-02**: Syntax highlighting for command input
- **ESHELL-03**: Auto-suggestions from command history (fish-style)
- **ESHELL-04**: Multi-line command input support

### Advanced Session Management

- **ASESS-01**: List all active sessions across Code Interpreters
- **ASESS-02**: Named sessions (user-friendly aliases instead of raw IDs)
- **ASESS-03**: Auto-reconnect on network interruption

### Distribution

- **DIST-01**: Published to PyPI (`pip install ci-shell`)
- **DIST-02**: Homebrew formula for macOS/Linux

## Out of Scope

| Feature | Reason |
|---------|--------|
| GUI or web interface | This is a terminal tool, period |
| Multi-session multiplexing (tmux-style) | One session per shell instance; use tmux itself for multiplexing |
| LLM-powered command generation | Direct tool invocation, not an AI agent |
| Modifying Code Interpreter service | We wrap existing APIs, not extend them |
| Windows support | macOS/Linux first; Windows deferred |
| Docker/container packaging | Unnecessary for a CLI tool that needs local filesystem access |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| EXEC-01 | Phase 1 | Pending |
| EXEC-02 | Phase 2 | Pending |
| EXEC-03 | Phase 2 | Pending |
| EXEC-04 | Phase 2 | Pending |
| EXEC-05 | Phase 1 | Pending |
| SESS-01 | Phase 1 | Pending |
| SESS-02 | Phase 3 | Pending |
| SESS-03 | Phase 3 | Pending |
| SESS-04 | Phase 3 | Pending |
| SESS-05 | Phase 3 | Pending |
| FILE-01 | Phase 4 | Pending |
| FILE-02 | Phase 4 | Pending |
| FILE-03 | Phase 4 | Pending |
| FILE-04 | Phase 4 | Pending |
| CONF-01 | Phase 1 | Pending |
| CONF-02 | Phase 1 | Pending |
| CONF-03 | Phase 5 | Pending |
| CONF-04 | Phase 5 | Pending |
| API-01 | Phase 1 | Pending |
| API-02 | Phase 1 | Pending |
| API-03 | Phase 1 | Pending |
| API-04 | Phase 2 | Pending |

**Coverage:**
- v1 requirements: 22 total
- Mapped to phases: 22
- Unmapped: 0

---
*Requirements defined: 2026-02-19*
*Last updated: 2026-02-19 after research synthesis*
