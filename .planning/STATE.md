# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-19)

**Core value:** Typing a command into ci-shell and seeing the output should feel identical to typing it into a local terminal. Zero ceremony between "I want to run something" and running it.
**Current focus:** Phase 1 - Project Setup + API Discovery

## Current Position

Phase: 1 of 5 (Project Setup + API Discovery)
Plan: 2 of 3 in current phase
Status: Executing — Plan 01-02 complete, Plan 01-03 next
Last activity: 2026-02-20 — Plan 01-02 executed (AWSClient + Executor)

Progress: [██████░░░░] 13%

## Performance Metrics

**Velocity:**
- Total plans completed: 2
- Average duration: 3.5 min
- Total execution time: 0.12 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01 | 2 | 7 min | 3.5 min |

**Recent Trend:**
- Last 5 plans: 01-01 (4 min), 01-02 (3 min)
- Trend: Stable

*Updated after each plan completion*

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Interactive shell as primary interface (user's core need is terminal-like experience for experimentation)
- Use AgentCore **direct APIs** (InvokeCodeInterpreter with tools), NOT agent-runtime invoke_agent path
- Language: Python 3.10+ with boto3, prompt_toolkit, click, rich (consensus from research)
- Click group (not command) for CLI to support future subcommands (01-01)
- No Click envvar= on options to preserve 3-layer precedence (01-01)
- Autouse conftest fixture to clean AWS/CI_SHELL env vars for test isolation (01-01)
- 120s read timeout on bedrock-agent-runtime client for code execution latency (01-02)
- Adaptive retry (3 attempts) for bedrock-agent-runtime API calls (01-02)
- Lazy property pattern for session/client to defer AWS resource creation (01-02)
- Actionable multi-line error messages for credential failures (01-02)

### Phase 1 Plans

- **01-01-PLAN.md** (Wave 1): Package structure + ConfigManager with 3-layer precedence
  - Requirements: SETUP-01, SETUP-02, SETUP-03, SETUP-04
  - 2 tasks: scaffolding → ConfigManager + CLI + tests
- **01-02-PLAN.md** (Wave 2, depends on 01-01): AWS client + executor + exec subcommand
  - Requirements: SETUP-03, SETUP-05
  - 2 tasks: AWSClient with credential validation → Executor with invoke_inline_agent

### Pending Todos

None yet.

### Blockers/Concerns

**Phase 1 Critical Unknowns (must resolve):**
- Exact boto3 client name for AgentCore Code Interpreter unknown (candidates: `bedrock-agentcore`, `bedrock-agentcore-runtime`)
- API method signatures undocumented in public boto3 docs
- Full tool enumeration beyond executeCommand and readFile needed
- Session TTL mechanics unclear (PROJECT.md says 8 hours, agent-runtime shows configurable idle timeouts)

**Phase 3 Considerations:**
- InvokeCodeInterpreter response format (stdout/stderr/exit code structure) needs validation
- Streaming output may require polling or event-based calls

**Phase 4 Considerations:**
- File transfer via base64 encoding with constraints (max 5 files, 10MB input, 1MB per output)

## Session Continuity

Last session: 2026-02-20 (plan 01-02 execution)
Stopped at: Completed 01-02-PLAN.md. Ready for 01-03-PLAN.md (exec subcommand + end-to-end test)
Resume file: None
