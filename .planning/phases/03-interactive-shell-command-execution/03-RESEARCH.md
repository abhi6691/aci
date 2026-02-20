# Phase 3: Interactive Shell + Command Execution - Research

**Researched:** 2026-02-19
**Domain:** Interactive REPL + bedrock-agentcore API refactor
**Confidence:** HIGH

## Summary

Phase 3 requires two major efforts: (1) refactoring from `bedrock-agent-runtime` / `invoke_inline_agent` to the `bedrock-agentcore` direct API using `invoke_code_interpreter`, and (2) building an interactive REPL using `prompt_toolkit`. The API refactor is well-documented with official AWS docs confirming the complete `bedrock-agentcore` client surface including session management, synchronous/async command execution, and structured response format with separate stdout/stderr/exitCode fields. The prompt_toolkit library is mature (v3.0.52, pure Python) and provides all needed REPL features out of the box: persistent history, reverse search, key bindings, auto-suggestions, and multi-line input.

**Primary recommendation:** Use `executeCommand` for synchronous short commands and `startCommandExecution` + `getTask` polling for long-running commands. Build the REPL on `prompt_toolkit.PromptSession` with `FileHistory` for persistence. The API response `structuredContent` field provides clean stdout/stderr separation and exit codes natively.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **API refactor:** Switch boto3 client from `bedrock-agent-runtime` to `bedrock-agentcore`. Replace `invoke_inline_agent` with `invoke_code_interpreter`. Replace Phase 1 session management (UUID4) with `start_code_interpreter_session` / `stop_code_interpreter_session`. Use `codeInterpreterIdentifier: "aws.codeinterpreter.v1"`. No LLM needed.
- **Available tools:** executeCode, executeCommand, startCommandExecution, getTask, stopTask, writeFiles, readFiles, removeFiles, listFiles
- **Prompt format:** `ci-shell:session-name>` (e.g., `ci-shell:quick-fox>`)
- **No remote CWD in prompt** -- keep simple, use `pwd` if needed
- **Multi-line input:** Auto-detect open brackets/quotes, wait for completion (Python REPL style)
- **Error/stderr:** Both red color AND `[stderr]` prefix -- redundant but unmissable
- **Agent text:** Hidden by default -- only show code/command output (toggle for verbose)
- **Exit codes:** Never shown automatically -- tracked internally, user checks with `$?` or equivalent
- **Timeouts:** Yellow-colored warning "Command timed out"
- **Default mode:** Shell (all input goes to `executeCommand` via PTY)
- **Python one-liners:** `!python print('hello')` prefix sends to `executeCode`
- **Python subshell:** Type `python` to enter persistent Python mode, `exit()` returns to shell mode
- **No LLM interpretation** -- commands go directly to Code Interpreter tools
- **`ci-shell` no args:** Auto-resume most recent session (or create new), drop into REPL
- **Welcome:** Brief one-line status: "ci-shell:quick-fox (us-west-2) -- expires in 7h 45m"
- **Exit (Ctrl+D or `exit`):** Suspend session (keep alive), reconnect next time
- **Long-running commands:** Block with spinner while polling `getTask`, Ctrl+C cancels via `stopTask`

### Claude's Discretion

- Prompt color scheme with prompt_toolkit
- Exact spinner implementation for long-running commands
- How to detect multi-line input (bracket/quote matching heuristics)
- Command history file format and max size
- Ctrl+R reverse search implementation details

### Deferred Ideas (OUT OF SCOPE)

None -- discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXEC-01 | User can type a shell command and see stdout output | `executeCommand` tool returns `structuredContent.stdout`; `PromptSession` REPL loop |
| EXEC-02 | User can see stderr/error output distinguished from stdout | `structuredContent.stderr` is a separate field; use red + `[stderr]` prefix per CONTEXT.md |
| EXEC-03 | Commands executed via AgentCore executeCommand through InvokeCodeInterpreter | `invoke_code_interpreter(name="executeCommand", arguments={"command": "..."})` -- verified in API docs |
| EXEC-04 | Exit codes surfaced when available | `structuredContent.exitCode` returned by API; track internally, expose via `$?` |
| EXEC-05 | Long-running output streams to terminal | `startCommandExecution` + `getTask` polling pattern; `taskStatus` in response |
| SHELL-01 | Interactive REPL with `ci-shell` command | `prompt_toolkit.PromptSession` with REPL loop |
| SHELL-02 | Command prompt (`ci-shell>`) | Custom formatted prompt via prompt_toolkit style tuples |
| SHELL-03 | Command history persists across sessions | `FileHistory("~/.config/ci-shell/history")` |
| SHELL-04 | Ctrl+R reverse incremental search | Built into prompt_toolkit (Emacs mode default) |
| SHELL-05 | Exit cleanly with `exit`, Ctrl+D, or double Ctrl+C | `EOFError` for Ctrl+D; `KeyboardInterrupt` for Ctrl+C; `exit` string check |
| SHELL-06 | Ctrl+C cancels current input | Default prompt_toolkit behavior in Emacs mode |
</phase_requirements>

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| prompt_toolkit | 3.0.52 | Interactive REPL, history, key bindings, styled prompts | Industry standard Python REPL library; used by IPython, AWS CLI, pgcli; pure Python, no C extensions |
| boto3 | >=1.34.0 | AWS SDK for bedrock-agentcore client | Required for `invoke_code_interpreter`, `start_code_interpreter_session`, `stop_code_interpreter_session` |
| click | >=8.0.0 | CLI framework (existing) | Already used in Phase 1/2 for CLI entry points |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pygments | >=2.0 | Syntax highlighting for Python mode | Required by prompt_toolkit for code highlighting; already a prompt_toolkit dependency |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| prompt_toolkit | readline | readline lacks async, multi-line, styled prompts; prompt_toolkit is strictly superior for interactive shells |
| prompt_toolkit | rich.prompt | Rich focuses on output formatting, not input; prompt_toolkit handles both input and output |

**Installation:**
```bash
pip install prompt-toolkit>=3.0.0
```

Note: prompt_toolkit depends only on `wcwidth` -- very lightweight addition.

## Architecture Patterns

### Recommended Module Structure

```
src/ci_shell/
  repl.py          # InteractiveShell class with REPL loop
  agentcore.py     # AgentCoreClient (replaces parts of client.py + executor.py)
  output.py        # OutputFormatter for stdout/stderr/error coloring
  cli.py           # Updated: add shell subcommand / default invocation
  session.py       # Updated: use start_code_interpreter_session / stop_code_interpreter_session
```

### Pattern 1: AgentCore Client Wrapper

**What:** Thin wrapper around boto3 `bedrock-agentcore` client that maps tool invocations to typed results.

**When to use:** All code execution and command execution paths.

```python
# Source: AWS bedrock-agentcore API docs
import boto3
from dataclasses import dataclass
from typing import Optional

@dataclass
class CommandResult:
    stdout: str
    stderr: str
    exit_code: Optional[int]
    execution_time: Optional[float]
    is_error: bool
    task_id: Optional[str] = None
    task_status: Optional[str] = None

class AgentCoreClient:
    def __init__(self, region: str, profile: str):
        session = boto3.Session(profile_name=profile, region_name=region)
        self._client = session.client(
            "bedrock-agentcore",
            endpoint_url=f"https://bedrock-agentcore.{region}.amazonaws.com",
        )
        self._ci_identifier = "aws.codeinterpreter.v1"

    def start_session(self, name: str, timeout_seconds: int = 3600) -> str:
        response = self._client.start_code_interpreter_session(
            codeInterpreterIdentifier=self._ci_identifier,
            name=name,
            sessionTimeoutSeconds=timeout_seconds,
        )
        return response["sessionId"]

    def stop_session(self, session_id: str) -> None:
        self._client.stop_code_interpreter_session(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
        )

    def execute_command(self, session_id: str, command: str) -> CommandResult:
        response = self._client.invoke_code_interpreter(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
            name="executeCommand",
            arguments={"command": command},
        )
        return self._parse_stream(response)

    def execute_code(self, session_id: str, code: str, language: str = "python") -> CommandResult:
        response = self._client.invoke_code_interpreter(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
            name="executeCode",
            arguments={"language": language, "code": code},
        )
        return self._parse_stream(response)

    def start_async_command(self, session_id: str, command: str) -> str:
        response = self._client.invoke_code_interpreter(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
            name="startCommandExecution",
            arguments={"command": command},
        )
        result = self._parse_stream(response)
        return result.task_id

    def get_task(self, session_id: str, task_id: str) -> CommandResult:
        response = self._client.invoke_code_interpreter(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
            name="getTask",
            arguments={"taskId": task_id},
        )
        return self._parse_stream(response)

    def stop_task(self, session_id: str, task_id: str) -> None:
        self._client.invoke_code_interpreter(
            codeInterpreterIdentifier=self._ci_identifier,
            sessionId=session_id,
            name="stopTask",
            arguments={"taskId": task_id},
        )

    def _parse_stream(self, response) -> CommandResult:
        """Parse streaming response from invoke_code_interpreter."""
        stdout = ""
        stderr = ""
        exit_code = None
        execution_time = None
        is_error = False
        task_id = None
        task_status = None

        for event in response["stream"]:
            if "result" in event:
                result = event["result"]
                is_error = result.get("isError", False)

                # Extract structured content (executeCommand, startCommandExecution, getTask)
                sc = result.get("structuredContent", {})
                if sc:
                    stdout = sc.get("stdout", "")
                    stderr = sc.get("stderr", "")
                    exit_code = sc.get("exitCode")
                    execution_time = sc.get("executionTime")
                    task_id = sc.get("taskId")
                    task_status = sc.get("taskStatus")

                # Extract text content (executeCode, file ops)
                for item in result.get("content", []):
                    if item.get("type") == "text":
                        stdout += item.get("text", "")

        return CommandResult(
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            execution_time=execution_time,
            is_error=is_error,
            task_id=task_id,
            task_status=task_status,
        )
```

### Pattern 2: Interactive Shell REPL

**What:** prompt_toolkit-based REPL with session management, history, and output formatting.

```python
# Source: prompt_toolkit 3.0.52 official docs
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.styles import Style
from prompt_toolkit.formatted_text import FormattedText

class InteractiveShell:
    def __init__(self, client, session_name, session_id, region, config_dir):
        self._client = client
        self._session_name = session_name
        self._session_id = session_id
        self._last_exit_code = 0
        self._python_mode = False

        style = Style.from_dict({
            "prompt": "#00aa00 bold",
            "colon": "#888888",
        })

        history_path = config_dir / "history"
        self._prompt_session = PromptSession(
            history=FileHistory(str(history_path)),
            auto_suggest=AutoSuggestFromHistory(),
            style=style,
            enable_history_search=True,  # Ctrl+R
        )

    def _get_prompt(self):
        return FormattedText([
            ("class:prompt", "ci-shell"),
            ("class:colon", ":"),
            ("class:prompt", self._session_name),
            ("", "> "),
        ])

    def run(self):
        while True:
            try:
                text = self._prompt_session.prompt(self._get_prompt())
                if not text.strip():
                    continue
                self._handle_input(text)
            except KeyboardInterrupt:
                continue  # Ctrl+C clears line
            except EOFError:
                break  # Ctrl+D exits

    def _handle_input(self, text):
        stripped = text.strip()
        if stripped in ("exit", "quit"):
            raise EOFError()
        elif stripped == "$?":
            print(str(self._last_exit_code))
        elif stripped == "python":
            self._python_mode = True
            # Enter Python subshell mode
        elif stripped.startswith("!python "):
            code = stripped[8:]
            result = self._client.execute_code(self._session_id, code)
            self._display_result(result)
        else:
            result = self._client.execute_command(self._session_id, stripped)
            self._display_result(result)
```

### Pattern 3: Async Command Polling for Long-Running Commands

**What:** Use `startCommandExecution` + `getTask` loop for commands that may take time.

**When to use:** When a heuristic suggests the command may be long-running, or when a synchronous `executeCommand` times out.

```python
import time
import threading

def execute_with_polling(client, session_id, command, poll_interval=1.0):
    """Execute command asynchronously with polling."""
    task_id = client.start_async_command(session_id, command)

    try:
        while True:
            result = client.get_task(session_id, task_id)
            if result.task_status in ("completed", "failed"):
                return result
            # Show spinner / partial output
            time.sleep(poll_interval)
    except KeyboardInterrupt:
        client.stop_task(session_id, task_id)
        print("\nCommand cancelled.")
        return None
```

### Anti-Patterns to Avoid

- **Using invoke_inline_agent for direct execution:** The old LLM-mediated path adds latency and unpredictability. Use `invoke_code_interpreter` directly.
- **Generating UUID4 session IDs locally:** The new API generates session IDs via `start_code_interpreter_session`. Do not create them client-side.
- **Blocking the REPL on synchronous executeCommand for all commands:** Use async execution (`startCommandExecution` + `getTask`) for potentially long-running commands to allow Ctrl+C cancellation.
- **Parsing stdout/stderr from combined text output:** The new API provides `structuredContent` with separate `stdout` and `stderr` fields -- use them directly.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Interactive prompt with history | Custom readline wrapper | `prompt_toolkit.PromptSession` | Handles Unicode, multi-line, async, key bindings, auto-suggest |
| Reverse history search | Custom search implementation | `prompt_toolkit` built-in Ctrl+R | Free with `enable_history_search=True` |
| Persistent history | Manual file I/O | `prompt_toolkit.history.FileHistory` | Thread-safe, handles encoding, deduplication |
| Colored output | Manual ANSI escape codes | `click.style()` or `prompt_toolkit.print_formatted_text` | Cross-platform, respects NO_COLOR |
| Terminal spinner | Custom thread with print | `itertools.cycle` with `sys.stderr.write` or simple chars | Keep it minimal; avoid heavy deps like `rich` for just a spinner |
| Multi-line bracket detection | Regex-only approach | Token counting (count `([{` vs `)]}` and quote state) | Simple state machine is more reliable than regex |

## Common Pitfalls

### Pitfall 1: Endpoint URL Required for bedrock-agentcore

**What goes wrong:** boto3 may not resolve the `bedrock-agentcore` service endpoint automatically in all regions.
**Why it happens:** The service is relatively new and may not be in the default endpoint configuration.
**How to avoid:** Always pass `endpoint_url=f"https://bedrock-agentcore.{region}.amazonaws.com"` when creating the client. All AWS documentation examples include this.
**Warning signs:** `EndpointConnectionError` or `Could not connect to the endpoint URL`.

### Pitfall 2: Session ID Format Change

**What goes wrong:** Phase 1/2 uses UUID4 as session IDs for `invoke_inline_agent`. The new API generates session IDs via `start_code_interpreter_session` with pattern `[0-9a-zA-Z]{1,40}`.
**Why it happens:** Different API, different session management.
**How to avoid:** Store the session ID returned by `start_code_interpreter_session`, never generate locally.
**Warning signs:** `ValidationException` or `ResourceNotFoundException` when invoking.

### Pitfall 3: Stream Response Must Be Consumed

**What goes wrong:** `invoke_code_interpreter` returns `response["stream"]` which is a generator/event stream. If not iterated, results are lost.
**Why it happens:** The API uses HTTP streaming for responses.
**How to avoid:** Always iterate the stream: `for event in response["stream"]: ...`
**Warning signs:** Empty results or hanging connections.

### Pitfall 4: Mixing executeCommand and startCommandExecution

**What goes wrong:** Using `executeCommand` for long-running commands blocks without ability to cancel.
**Why it happens:** `executeCommand` is synchronous -- no task ID, no cancellation.
**How to avoid:** Use `executeCommand` for quick commands; use `startCommandExecution` + `getTask` + `stopTask` for commands that might be long-running. The CONTEXT.md decision says to block with spinner while polling `getTask`, with Ctrl+C cancelling via `stopTask`.
**Warning signs:** Unresponsive shell during long commands.

### Pitfall 5: prompt_toolkit and Standard Output Conflicts

**What goes wrong:** Printing to stdout while prompt_toolkit is rendering causes visual corruption.
**Why it happens:** prompt_toolkit manages the terminal buffer; direct `print()` interferes.
**How to avoid:** Use `prompt_toolkit.print_formatted_text()` for output, or print between prompts (not during). In the REPL loop, output happens between prompt calls, which is safe.
**Warning signs:** Garbled terminal output, cursor position errors.

### Pitfall 6: Two boto3 Client Names for Different Operations

**What goes wrong:** Using `bedrock-agentcore` for control plane operations (create/delete interpreter) or `bedrock-agentcore-control` for data plane operations.
**Why it happens:** AWS splits control plane (`bedrock-agentcore-control`) and data plane (`bedrock-agentcore`) into separate clients.
**How to avoid:** Use `bedrock-agentcore` (data plane) for: `start_code_interpreter_session`, `stop_code_interpreter_session`, `invoke_code_interpreter`, `get_code_interpreter_session`. Use `bedrock-agentcore-control` (control plane) only for: `create_code_interpreter`, `delete_code_interpreter`, `list_code_interpreters`. ci-shell only needs the data plane client since it uses `aws.codeinterpreter.v1` (managed resource).
**Warning signs:** `UnknownServiceError` if using the wrong client for an operation.

## Code Examples

### Complete executeCommand Flow

```python
# Source: AWS bedrock-agentcore API docs (verified)
import boto3

client = boto3.client(
    "bedrock-agentcore",
    region_name="us-west-2",
    endpoint_url="https://bedrock-agentcore.us-west-2.amazonaws.com",
)

# Start session
session = client.start_code_interpreter_session(
    codeInterpreterIdentifier="aws.codeinterpreter.v1",
    name="my-session",
    sessionTimeoutSeconds=3600,
)
session_id = session["sessionId"]

# Execute a terminal command
response = client.invoke_code_interpreter(
    codeInterpreterIdentifier="aws.codeinterpreter.v1",
    sessionId=session_id,
    name="executeCommand",
    arguments={"command": "ls -la"},
)

# Parse streaming response
for event in response["stream"]:
    if "result" in event:
        result = event["result"]
        sc = result.get("structuredContent", {})
        if sc.get("stdout"):
            print(sc["stdout"])
        if sc.get("stderr"):
            print(f"[stderr] {sc['stderr']}", file=sys.stderr)
        # exit_code = sc.get("exitCode")

# Stop session
client.stop_code_interpreter_session(
    codeInterpreterIdentifier="aws.codeinterpreter.v1",
    sessionId=session_id,
)
```

### Async Long-Running Command

```python
# Source: AWS bedrock-agentcore API docs (verified)
import time

# Start async command
response = client.invoke_code_interpreter(
    codeInterpreterIdentifier="aws.codeinterpreter.v1",
    sessionId=session_id,
    name="startCommandExecution",
    arguments={"command": "sleep 10 && echo done"},
)

# Get task ID from response
task_id = None
for event in response["stream"]:
    if "result" in event:
        sc = event["result"].get("structuredContent", {})
        task_id = sc.get("taskId")

# Poll for completion
while True:
    poll_response = client.invoke_code_interpreter(
        codeInterpreterIdentifier="aws.codeinterpreter.v1",
        sessionId=session_id,
        name="getTask",
        arguments={"taskId": task_id},
    )
    for event in poll_response["stream"]:
        if "result" in event:
            sc = event["result"].get("structuredContent", {})
            status = sc.get("taskStatus")
            if status in ("completed", "failed"):
                print(sc.get("stdout", ""))
                break
    else:
        time.sleep(1)
        continue
    break

# Cancel if needed
# client.invoke_code_interpreter(name="stopTask", arguments={"taskId": task_id}, ...)
```

### prompt_toolkit REPL with History and Auto-Suggest

```python
# Source: prompt_toolkit 3.0.52 official docs (verified)
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.styles import Style

style = Style.from_dict({
    "session": "#00aa00 bold",
    "separator": "#888888",
})

session = PromptSession(
    history=FileHistory(str(Path.home() / ".config" / "ci-shell" / "history")),
    auto_suggest=AutoSuggestFromHistory(),
    style=style,
    enable_history_search=True,
)

def get_prompt(session_name):
    return FormattedText([
        ("class:session", f"ci-shell:{session_name}"),
        ("", "> "),
    ])

while True:
    try:
        text = session.prompt(get_prompt("quick-fox"))
        if text.strip():
            # Execute command and display result
            pass
    except KeyboardInterrupt:
        continue  # Ctrl+C clears current input
    except EOFError:
        break  # Ctrl+D exits shell
```

## State of the Art

| Old Approach (Phase 1/2) | Current Approach (Phase 3) | What Changed | Impact |
|--------------------------|---------------------------|--------------|--------|
| `bedrock-agent-runtime` client | `bedrock-agentcore` client | New service name for direct Code Interpreter access | Complete client replacement |
| `invoke_inline_agent` with LLM | `invoke_code_interpreter` direct | No LLM in execution loop | Lower latency, predictable output |
| UUID4 local session IDs | Server-generated session IDs via `start_code_interpreter_session` | API manages sessions | SessionManager refactor needed |
| `orchestrationTrace.codeInterpreterInvocationOutput` | `structuredContent` with stdout/stderr/exitCode | Clean response format | Simpler parsing, native error separation |
| Single synchronous execution path | Sync (`executeCommand`) + Async (`startCommandExecution`/`getTask`/`stopTask`) | Long-running command support | Cancellation and polling capabilities |
| `actionGroups: [{parentActionGroupSignature: "AMAZON.CodeInterpreter"}]` | `name: "executeCommand"` tool parameter | Tool-based invocation | Much simpler API surface |

**Deprecated/outdated:**
- `invoke_inline_agent` with `AMAZON.CodeInterpreter` action group: Still works but adds LLM latency and cost. The direct `invoke_code_interpreter` path is preferred for shell-like tools.
- `foundationModel` parameter: Not needed with `invoke_code_interpreter` -- no LLM involved.
- Local UUID4 session management: Replaced by API-managed sessions.

## Open Questions

1. **Whether `executeCommand` returns streaming output incrementally or all at once**
   - What we know: The response is an event stream (`response["stream"]`), suggesting streaming capability
   - What's unclear: Whether multiple events are emitted during execution or only a final event
   - Recommendation: Implement sync `executeCommand` first; if output arrives only at completion, use `startCommandExecution` + `getTask` polling for all commands to enable progressive output display

2. **`sessionTimeoutSeconds` behavior: idle timeout or absolute timeout**
   - What we know: API docs say "session automatically terminates if there is no activity" (suggesting idle timeout); min 60s, max 28800s (8 hours), default 900s
   - What's unclear: Whether invoking `invoke_code_interpreter` resets the timer
   - Recommendation: Use 3600s (1 hour) as default; handle `ResourceNotFoundException` gracefully with auto-reconnect

3. **Whether `codeInterpreterIdentifier` can be the custom CI ID or only `aws.codeinterpreter.v1`**
   - What we know: Docs show both `aws.codeinterpreter.v1` (managed) and custom IDs from `create_code_interpreter`
   - What's unclear: Whether ci-shell's configured `ci_id` maps to a custom identifier
   - Recommendation: Use `aws.codeinterpreter.v1` by default; allow override via config `ci_id` field

## Sources

### Primary (HIGH confidence)
- AWS bedrock-agentcore API Reference: `InvokeCodeInterpreter`, `StartCodeInterpreterSession`, `StopCodeInterpreterSession` -- full request/response schemas, tool names, structured content fields
- AWS bedrock-agentcore Developer Guide: "Executing code", "Using AgentCore Code Interpreter directly", "Code Interpreter API Reference Examples" -- boto3 code examples for all tool types
- prompt_toolkit 3.0.52 official documentation -- PromptSession, FileHistory, key bindings, auto-suggest, styled prompts

### Secondary (MEDIUM confidence)
- AWS bedrock-agentcore Developer Guide: "Using Terminal Commands with an execution role" -- S3 integration pattern showing executeCommand with custom CI ID
- prompt_toolkit PyPI page -- version 3.0.52, Python >=3.8 support confirmed

### Tertiary (LOW confidence)
- Async command behavior (startCommandExecution + getTask polling interval and response format) -- documented in API reference but not tested; streaming semantics unclear

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- prompt_toolkit and boto3 bedrock-agentcore both verified via official docs
- Architecture: HIGH -- API response format (`structuredContent` with stdout/stderr/exitCode) confirmed from API reference
- Pitfalls: MEDIUM -- endpoint URL requirement and two-client split verified; streaming behavior needs validation

**Research date:** 2026-02-19
**Valid until:** 2026-03-19 (stable APIs, 30-day validity)
