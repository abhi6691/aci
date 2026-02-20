# Code Interpreter Shell (ci-shell)

## What This Is

A CLI tool that provides an interactive shell experience on top of AWS AgentCore Code Interpreter. Instead of manually creating sessions and formatting invoke commands through the AWS CLI, users get a terminal-like interface — type commands, see output, transfer files — as if SSH'd into a remote machine running on Code Interpreter.

## Core Value

Typing a command into ci-shell and seeing the output should feel identical to typing it into a local terminal. Zero ceremony between "I want to run something" and running it.

## Requirements

### Validated

- ✓ Shareable — configurable for different users/teams, not hardcoded to one person — Phase 1
- ✓ Discover and expose all available invoke API tools (executeCommand, readFile, and others) — Phase 1
- ✓ Automatic session creation on a specified Code Interpreter (no manual setup) — Phase 2
- ✓ Session suspend/resume — reconnect to an existing session within its 8-hour lifespan — Phase 2
- ✓ Explicit session kill — close session permanently, no reuse — Phase 2

### Active

None — all v1.0 requirements validated.

### Validated (continued)

- Interactive shell with command prompt, stdout/stderr output, and command history — Phase 3
- Push local files into Code Interpreter environment (upload) — Phase 4
- Pull files from Code Interpreter to local machine (download) — Phase 4

### Out of Scope

- GUI or web interface — this is a terminal tool
- Multi-session multiplexing (tmux-style) — one session at a time per shell instance
- Modifying Code Interpreter itself — we wrap the existing APIs, not extend them

## Context

- AgentCore Code Interpreter is accessed via `bedrock-agent-runtime` boto3 client with `invoke_inline_agent` method
- `AMAZON.CodeInterpreter` action group signature provisions Code Interpreter automatically — no separate CI ID needed for API calls
- Code Interpreter runs Python 3.11.8 in a Docker container at `/opt/amazon/ci-repl-agent/var/files`
- Code Interpreter sessions last 8 hours, after which they expire
- The user has persistent Code Interpreter instances (same CI ID reused across sessions)
- The invoke response uses EventStream format: trace → orchestrationTrace → observation → codeInterpreterInvocationOutput → executionOutput
- Only `print()` output appears in executionOutput; assignments produce agent text only
- Target audience is developers who experiment with Code Interpreter frequently and want less friction

## Constraints

- **API dependency**: Must work with existing AgentCore/Bedrock APIs as-is — no server-side changes
- **Auth**: Must use standard AWS credential chain (profiles, SSO, env vars)
- **Session limits**: 8-hour session lifespan is a hard constraint from the service
- **Shareability**: Configuration (CI ID, AWS region, profile) must be externalizable, not baked in

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Interactive shell as primary interface | User's core need is terminal-like experience for experimentation | Confirmed — Phase 1 |
| Python 3.10+ with boto3, Click, prompt_toolkit, Rich | Best fit for AWS SDK integration and terminal UX | Shipped — Phase 1 |
| Use invoke_inline_agent with AMAZON.CodeInterpreter | Direct API path, no agent-runtime needed | Validated end-to-end — Phase 1 |
| ci-id not required by invoke_inline_agent API | Code Interpreter provisioned via action group signature | Discovered — Phase 1 |
| 3-layer config precedence (file < env < CLI) | Standard convention, prevents accidental overrides | Shipped with 10 tests — Phase 1 |
| Click group (not command) for CLI | Supports subcommands: exec, info, future start/resume/kill | Shipped — Phase 1 |
| Lazy property pattern for AWS resources | Defer session/client creation until first use | Shipped — Phase 1 |
| Exit codes: 0=success, 1=user error, 2=system error | Standard convention for automation | Shipped — Phase 1 |
| Docker-style adjective-noun session names | Memorable, easy to type, avoids raw UUIDs | Shipped — Phase 2 |
| Atomic file writes for session state | tempfile + os.replace prevents corruption | Shipped — Phase 2 |
| exec auto-resumes most recent session | Zero ceremony for common case | Shipped — Phase 2 |
| Session status messages to stderr | Avoids polluting piped stdout | Shipped — Phase 2 |
| AgentCoreClient for direct tool invocation | invoke_code_interpreter replaces invoke_inline_agent — no LLM in execution loop | Shipped — Phase 3 |
| prompt_toolkit with FileHistory | Persistent history, Ctrl+R, auto-suggest, styled prompt | Shipped — Phase 3 |
| FileTransferManager as orchestration layer | Separates file transfer logic from UI (CLI/REPL) | Shipped — Phase 4 |
| Binary upload via base64 + CI-side decode | writeFiles accepts text only; base64 pipeline handles binary transparently | Shipped — Phase 4 |
| 75MB upload limit (100MB API - 33% base64 overhead) | Conservative limit prevents API payload errors | Shipped — Phase 4 |
| upload/download naming (not push/pull) | Clearer intent, consistent with scp mental model | Shipped — Phase 4 |

---
*Last updated: 2026-02-19 after Phase 4*
