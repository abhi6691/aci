# Research Synthesis: ci-shell

## Critical Finding: Two Code Interpreter APIs Exist

The research uncovered a critical distinction:

1. **Bedrock Agent Code Interpreter** — an `AMAZON.CodeInterpreter` action group within `invoke_agent`/`invoke_inline_agent`. Agent orchestration decides when to execute code. Individual tools (executeCommand, readFile) are abstracted away.

2. **AgentCore Code Interpreter** — a standalone service with direct APIs: `CreateCodeInterpreter`, `StartCodeInterpreterSession`, `InvokeCodeInterpreter`, `StopCodeInterpreterSession`. Has explicit tools like `executeCommand` and `readFile`.

**The user is using #2 (AgentCore).** They explicitly mentioned `executeCommand` as a tool in `invokeCodeInterpreter`. The IAM actions confirm this: `bedrock-agentcore:InvokeCodeInterpreter`. The prior-art researcher found an MCP server (`code-interpreter-mcp-server`) that wraps exactly this API using `bedrock-agentcore/code-interpreter` client.

**Implication:** Our wrapper targets the AgentCore Code Interpreter APIs directly, NOT the Bedrock Agent orchestration layer. This simplifies the architecture significantly — we don't need an LLM in the loop, just direct tool invocation.

## Consensus Across All Researchers

| Decision | Consensus | Confidence |
|----------|-----------|------------|
| Language: Python | 4/4 agree | HIGH |
| AWS SDK: boto3 | 4/4 agree | HIGH |
| Interactive shell: prompt_toolkit | 4/4 agree | HIGH |
| CLI framework: Click | 4/4 agree | HIGH |
| Output formatting: Rich | 3/4 mention | HIGH |
| Session storage: JSON files | 4/4 agree | HIGH |
| Config location: ~/.config/ci-shell/ | XDG-compliant | HIGH |
| Distribution: pip (primary) | 4/4 agree | HIGH |

## Technology Stack (Decided)

- **Python 3.10+** with boto3
- **Click** for CLI entry points and subcommands
- **prompt_toolkit** for the interactive shell (history, completion, auto-suggest)
- **Rich** for output formatting (colored output, progress bars, tables)
- **JSON files** for session state persistence (~/.config/ci-shell/)
- **pytest** for testing, unittest.mock for AWS API mocking

## Architecture Approach

```
User Terminal
    ↓ typed commands
ci-shell (prompt_toolkit REPL)
    ↓ maps to tool invocations
boto3.client('bedrock-agentcore') or similar
    ↓ InvokeCodeInterpreter(tool=executeCommand, ...)
AWS AgentCore Code Interpreter
    ↓ execution in sandbox
Results returned to REPL
```

**Key difference from Bedrock Agent approach:** No LLM orchestration needed. User types bash commands → we call `executeCommand` directly. User says "pull file" → we call `readFile` directly. This is a thin wrapper, not an AI agent.

## API Surface (Known vs Unknown)

### Known (HIGH confidence)
- Session lifecycle: create, start, stop, get, list sessions
- Invoke with tools: `executeCommand`, `readFile` confirmed by user
- Sessions last 8 hours
- 25 concurrent sessions per account
- File I/O: base64 encoded, max 5 files, 10MB total input, 1MB per output

### Unknown (Needs Phase 1 Discovery)
- Exact boto3 client name (`bedrock-agentcore`? `bedrock-agent-runtime`?)
- Full list of invoke tools beyond executeCommand and readFile (writeFile? installPackage?)
- Exact request/response JSON structure for InvokeCodeInterpreter
- How `executeCommand` returns stdout/stderr/exit code
- File path resolution in the sandbox
- Whether `readFile` supports binary files and directory listing

**Discovery strategy:** Phase 1 will start with hands-on API exploration — create a CI, start a session, invoke executeCommand, and inspect the response. The MCP server source code is the best reference for API patterns.

## Findings That Challenge PROJECT.md Assumptions

1. **"Automatic session creation on a specified Code Interpreter"** — Sessions have a create + start two-step process, not one-step. Need to handle both.

2. **"Discover and expose all available invoke API tools"** — Individual tools ARE available (unlike the Bedrock Agent approach). But exact tool list needs runtime discovery.

3. **"8-hour sessions"** — API research shows configurable idle timeout (60-3600s) PLUS the 8-hour max lifespan. Idle timeout may kill sessions before 8 hours.

4. **"Like SSH into a remote box"** — Since we're calling `executeCommand` per-command (not streaming a shell), there's no persistent shell state (environment variables, working directory) unless the sandbox preserves it across invocations. Needs validation.

## Recommended Phase Structure

### Phase 1: Foundation + API Discovery
- Project scaffolding (pyproject.toml, package structure)
- boto3 client discovery (find the right client/methods)
- Basic session lifecycle (create CI session, start, stop)
- Single command execution via executeCommand
- Parse and display stdout/stderr

### Phase 2: Interactive Shell
- prompt_toolkit REPL loop
- Command history (FileHistory)
- Signal handling (Ctrl+C, Ctrl+D)
- Session auto-creation on first command
- Error display and handling

### Phase 3: Session Management
- Suspend/resume (persist session ID locally)
- Session listing and status
- Explicit kill command
- Auto-detect expired sessions

### Phase 4: File Operations
- Pull files from CI (readFile → local)
- Push files to CI (local → writeFile or equivalent)
- Progress display with Rich
- File listing in CI environment

### Phase 5: Polish & Distribution
- Configuration file support (profiles, regions)
- Tab completion for commands
- pip-installable package
- Error recovery (session expiry, network issues)
- Testing

## Open Questions for Roadmap

1. **Working directory persistence** — Does `cd /tmp && pwd` in one invocation affect the next? Critical for terminal-like UX.
2. **Environment variable persistence** — Does `export FOO=bar` persist across invocations?
3. **Shell state** — Is there a way to maintain a persistent bash process, or is each executeCommand isolated?
4. **Streaming** — Does InvokeCodeInterpreter support streaming output, or is it request/response?
5. **writeFile tool** — Does it exist? If not, can we use executeCommand with `cat > file` as workaround?

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| boto3 client not found for AgentCore CI | LOW | HIGH | Fall back to raw HTTP calls or AWS CLI subprocess |
| No shell state persistence across invocations | MEDIUM | MEDIUM | Track cwd/env locally, prepend to each command |
| executeCommand doesn't return exit codes | MEDIUM | LOW | Infer from error field presence |
| File size limits too restrictive | LOW | LOW | Chunk large files, warn user |
| Idle timeout kills session unexpectedly | MEDIUM | MEDIUM | Track last activity, warn before timeout |

---
*Synthesized from 4 research documents on 2026-02-19*
