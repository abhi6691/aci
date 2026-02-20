# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-02-19)

**Core value:** Typing a command into ci-shell and seeing the output should feel identical to typing it into a local terminal. Zero ceremony between "I want to run something" and running it.
**Current focus:** Phase 1 - Project Setup + API Discovery

## Current Position

Phase: 1 of 5 (Project Setup + API Discovery) -- COMPLETE
Plan: 3 of 3 in current phase -- ALL PLANS COMPLETE
Status: Phase 01 complete. Ready for Phase 02 planning.
Last activity: 2026-02-20 — Plan 01-03 executed (exec subcommand + end-to-end validation)

Progress: [████████░░░░░░░░░░░░] 20%

## Performance Metrics

**Velocity:**
- Total plans completed: 3
- Average duration: 4.3 min
- Total execution time: 0.22 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01 | 3 | 13 min | 4.3 min |

**Recent Trend:**
- Last 5 plans: 01-01 (4 min), 01-02 (3 min), 01-03 (6 min)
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
- UUID4 session IDs for proof-of-concept exec (proper session management in Phase 2) (01-03)
- Exit code strategy: 0=success, 1=execution error, 2=system/auth error (01-03)
- Agent text as fallback output when no direct code output present (01-03)
- ci-id NOT required by invoke_inline_agent API -- Code Interpreter provisioned via action group signature (01-03)
- Click CliRunner with tmp_path config isolation for CLI integration testing (01-03)

### Phase 1 Plans (ALL COMPLETE)

- **01-01-PLAN.md** (Wave 1): Package structure + ConfigManager with 3-layer precedence
  - Requirements: SETUP-01, SETUP-02, SETUP-03, SETUP-04
  - 2 tasks: scaffolding -> ConfigManager + CLI + tests
- **01-02-PLAN.md** (Wave 2, depends on 01-01): AWS client + executor
  - Requirements: SETUP-03, SETUP-05
  - 2 tasks: AWSClient with credential validation -> Executor with invoke_inline_agent
- **01-03-PLAN.md** (Wave 3, depends on 01-01, 01-02): CLI exec subcommand + end-to-end validation
  - Requirements: SETUP-01, SETUP-02, SETUP-03, SETUP-04, SETUP-05
  - 2 tasks: Wire exec/info subcommands -> End-to-end validation + API discovery

### Pending Todos

None yet.

### Blockers/Concerns

**Phase 1 Critical Unknowns -- RESOLVED:**
- boto3 client: `bedrock-agent-runtime` with `invoke_inline_agent` method (confirmed working)
- Action group: `AMAZON.CodeInterpreter` as `parentActionGroupSignature` (confirmed)
- Response format: EventStream with `codeInterpreterInvocationOutput.executionOutput` (confirmed)
- Foundation model: `anthropic.claude-3-5-sonnet-20241022-v2:0` works in us-west-2 (confirmed)

**Phase 2 Considerations:**
- Session TTL mechanics still unclear (need to test multi-turn session persistence)
- Session IDs are flexible (UUIDs and arbitrary strings both accepted)

**Phase 3 Considerations:**
- Streaming output may require polling or event-based calls
- Code Interpreter runs Python 3.11.8 in Docker container at /opt/amazon/ci-repl-agent/var/files

**Phase 4 Considerations:**
- File transfer via base64 encoding with constraints (max 5 files, 10MB input, 1MB per output)

## Session Continuity

Last session: 2026-02-20 (plan 01-03 execution)
Stopped at: Completed 01-03-PLAN.md. Phase 01 complete. Ready for Phase 02 planning.
Resume file: None
