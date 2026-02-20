# Roadmap: ci-shell

**Created:** 2026-02-19
**Depth:** standard (5 phases)
**Coverage:** 31/31 v1 requirements mapped

## Milestone 1: v1 Release

### Phase 1: Project Setup + API Discovery

**Goal:** User can `pip install ci-shell` and the tool can successfully authenticate and invoke AgentCore Code Interpreter APIs.

**Requirements:** SETUP-01, SETUP-02, SETUP-03, SETUP-04, SETUP-05

**Plans:** 3/3 plans complete

Plans:
- [x] 01-01-PLAN.md — Package scaffolding + ConfigManager with 3-layer precedence
- [x] 01-02-PLAN.md — AWSClient + Executor with invoke_inline_agent and EventStream parsing
- [x] 01-03-PLAN.md — Wire exec subcommand and end-to-end API validation

---

### Phase 2: Session Lifecycle

**Goal:** User can create, resume, and kill Code Interpreter sessions without touching AWS CLI directly.

**Requirements:** SESS-01, SESS-02, SESS-03, SESS-04, SESS-05, SESS-06, SESS-07

**Plans:** 3/3 plans complete

Plans:
- [x] 02-01-PLAN.md — SessionManager with CRUD operations, name generator, and atomic persistence
- [x] 02-02-PLAN.md — CLI subcommands (start, resume, kill, sessions) + exec auto-resume
- [x] 02-03-PLAN.md — Unit tests for SessionManager + CLI integration tests

---

### Phase 3: Interactive Shell + Command Execution

**Goal:** User has a terminal-like REPL where typing commands produces output -- the core experience.

**Requirements:** EXEC-01, EXEC-02, EXEC-03, EXEC-04, EXEC-05, SHELL-01, SHELL-02, SHELL-03, SHELL-04, SHELL-05, SHELL-06

**Plans:** 4/4 plans complete

Plans:
- [x] 03-01-PLAN.md — API refactor: bedrock-agentcore client, session management, exec wiring
- [x] 03-02-PLAN.md — Output formatting (stdout/stderr/timeout coloring) + multi-line input detection
- [x] 03-03-PLAN.md — Interactive REPL with prompt_toolkit, command routing, async polling
- [x] 03-04-PLAN.md — Tests for AgentCoreClient, OutputFormatter, multi-line, REPL routing

---

### Phase 4: File Operations

**Goal:** User can transfer files between local machine and Code Interpreter environment, like scp.

**Requirements:** FILE-01, FILE-02, FILE-03, FILE-04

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

**Plans:** 3 plans

Plans:
- [ ] 05-01-PLAN.md — Retry decorator + error classification modules + AgentCoreClient integration
- [ ] 05-02-PLAN.md — Session expiry recovery in CLI/REPL + exit code standardization
- [ ] 05-03-PLAN.md — Error handling tests + distribution packaging (PyPI, README, v1.0.0)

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
*Last updated: 2026-02-20 after Phase 5 planning*
