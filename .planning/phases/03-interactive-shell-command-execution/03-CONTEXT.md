# Phase 3: Interactive Shell + Command Execution - Context

**Gathered:** 2026-02-20
**Status:** Ready for planning

<domain>
## Phase Boundary

Interactive REPL where users type commands and see output — the core ci-shell experience. Default to shell mode (terminal commands via PTY), with Python mode available. Includes command history, keyboard shortcuts, and clean session entry/exit. File operations are Phase 4.

**CRITICAL API CHANGE:** Phase 3 must refactor from `bedrock-agent-runtime` / `invoke_inline_agent` (Phase 1 approach) to the correct `bedrock-agentcore` direct API using `invoke_code_interpreter`. This removes the LLM from the execution loop — direct code/command execution with lower latency.

</domain>

<decisions>
## Implementation Decisions

### API refactor (required before REPL)
- Switch boto3 client from `bedrock-agent-runtime` to `bedrock-agentcore`
- Replace `invoke_inline_agent` with `invoke_code_interpreter` for tool invocation
- Replace Phase 1 session management (UUID4) with proper `start_code_interpreter_session` / `stop_code_interpreter_session`
- Use `codeInterpreterIdentifier: "aws.codeinterpreter.v1"` for all API calls
- No foundation model / LLM needed — direct execution
- Available tools via invoke_code_interpreter:
  - `executeCode` — Python execution: `{language: "python", code: "..."}`
  - `executeCommand` — Terminal commands in PTY: `{command: "ls -l"}`
  - `startCommandExecution` — Async commands: `{command: "..."}`
  - `getTask` — Poll async task status: `{taskId: "..."}`
  - `stopTask` — Cancel async task: `{taskId: "..."}`
  - `writeFiles` / `readFiles` / `removeFiles` / `listFiles` — File ops (Phase 4)

### Prompt and shell feel
- Prompt format: `ci-shell:session-name>` (e.g., `ci-shell:quick-fox>`)
- No remote CWD in prompt — keep it simple, use `pwd` if needed
- Multi-line input: auto-detect open brackets/quotes and wait for completion (Python REPL style)
- Prompt color: Claude's discretion — pick what works best with prompt_toolkit

### Output presentation
- Errors/stderr: both red color AND `[stderr]` prefix — redundant but unmissable
- Agent/explanatory text: hidden by default — only show code/command output (toggle for verbose)
- Exit codes: never shown automatically — tracked internally, user checks with special variable (`$?` or equivalent)
- Timeouts: yellow-colored warning "Command timed out"

### Command interpretation
- Default mode: shell (all input goes to `executeCommand` via PTY)
- Python one-liners: `!python print('hello')` prefix sends to `executeCode`
- Python subshell: type `python` to enter persistent Python mode, `exit()` returns to shell mode
- No LLM interpretation — commands go directly to Code Interpreter tools

### Session entry and exit
- `ci-shell` with no args: auto-resume most recent session (or create new), drop into REPL — zero friction
- Welcome: brief one-line status: "ci-shell:quick-fox (us-west-2) — expires in 7h 45m"
- Exit (Ctrl+D or `exit`): suspend session (keep alive) — `ci-shell` next time reconnects
- Long-running commands: block with spinner while polling `getTask`, Ctrl+C cancels via `stopTask`

### Claude's Discretion
- Prompt color scheme with prompt_toolkit
- Exact spinner implementation for long-running commands
- How to detect multi-line input (bracket/quote matching heuristics)
- Command history file format and max size
- Ctrl+R reverse search implementation details

</decisions>

<specifics>
## Specific Ideas

- The shell should feel like SSH into a remote machine — type commands, see output, no ceremony
- With executeCommand running in PTY, output should look like a real terminal (ANSI codes, colors from remote commands)
- The API refactor should preserve the existing `ci-shell exec` one-shot functionality while adding the interactive REPL
- Phase 2's SessionManager needs updating to use `start_code_interpreter_session` / `stop_code_interpreter_session` instead of invoke_inline_agent sessions

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 03-interactive-shell-command-execution*
*Context gathered: 2026-02-20*
