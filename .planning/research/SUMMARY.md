# Research Synthesis: ci-shell

## Executive Summary

ci-shell wraps AWS AgentCore Code Interpreter into an interactive terminal experience. Research across 4 streams converges on a clear implementation path: Python with boto3, prompt_toolkit for the REPL, Click for CLI structure, Rich for output formatting.

**Critical finding:** Two distinct API surfaces exist for Code Interpreter. The user's workflow uses **AgentCore's direct APIs** (`CreateCodeInterpreter`, `StartCodeInterpreterSession`, `InvokeCodeInterpreter` with tools like `executeCommand`, `readFile`), NOT the Bedrock agent-runtime `invoke_agent` path that routes through an AI agent. This distinction is architecturally fundamental — we're building a direct shell, not an AI-mediated experience.

## Two API Surfaces — Choosing the Right One

### Path A: Bedrock Agent Runtime (agent-mediated) — NOT our path
- `invoke_agent()` / `invoke_inline_agent()` with `AMAZON.CodeInterpreter` action group
- AI agent decides when/what code to execute based on natural language
- Returns orchestration traces, agent responses, and code execution results
- Good for AI assistants, NOT for direct terminal experience

### Path B: AgentCore Code Interpreter (direct invocation) — OUR path
- Dedicated IAM actions: `CreateCodeInterpreter`, `StartCodeInterpreterSession`, `InvokeCodeInterpreter`, `StopCodeInterpreterSession`
- Direct tool invocation: `executeCommand`, `readFile`, and likely `writeFile`
- User sends exact commands, gets exact output — terminal-like experience
- The MCP server precedent (`code-interpreter-mcp-server`) uses this path via `bedrock-agentcore` npm package

**Decision: Path B.** This matches the user's existing workflow and delivers the terminal-like experience they want.

**API Discovery Gap:** The exact boto3 client name for AgentCore Code Interpreter needs validation. Options:
1. `boto3.client('bedrock-agentcore')`
2. `boto3.client('bedrock-agentcore-runtime')`
3. A different service name not yet in public boto3

The `bedrock-agentcore` npm package and IAM action prefix (`bedrock-agentcore:*`) suggest the boto3 service name follows a similar pattern. Phase 1 must resolve this.

## Consensus Decisions

| Decision | Choice | Confidence | Evidence |
|----------|--------|------------|----------|
| Language | Python 3.10+ | HIGH | All 4 streams agree; boto3 ecosystem, prompt_toolkit, AWS CLI v2 is Python |
| AWS SDK | boto3 direct (not CLI subprocess) | HIGH | Better error handling, streaming, testing; prior-art confirms |
| Interactive shell | prompt_toolkit | HIGH | Production-proven (IPython, pgcli); history, completion, highlighting |
| CLI framework | click | HIGH | Decorator-based, automatic help, subcommands |
| Output formatting | rich | HIGH | Styled text, progress bars, tables |
| Config location | `~/.config/ci-shell/` (XDG) | HIGH | Modern pattern, gh CLI precedent |
| Session storage | JSON files initially | HIGH | Simple, debuggable; SQLite if queries needed later |
| Distribution | pip (primary) | HIGH | Standard Python packaging |

## Findings That Challenge PROJECT.md Assumptions

1. **Session duration** — PROJECT.md says "8 hours". Bedrock agent-runtime APIs show configurable `idleSessionTTLInSeconds` (60-3600s). AgentCore-specific session TTL may differ. Needs validation.

2. **"Easy thing to do"** — Core loop (send command, get output) IS straightforward with direct AgentCore APIs. But API discovery, response parsing, and file encoding (base64) add real complexity.

3. **File operations** — Not simple filesystem access. Files transferred via base64-encoded byte content or S3 references. Constraints: max 5 files, 10MB total input, 1MB per output file.

4. **Available tools** — User confirmed `executeCommand` and `readFile`. The MCP server precedent shows 10 tools including session management. Full tool enumeration needs discovery during Phase 1.

## Architecture Blueprint

```
User Terminal
    | stdin (shell commands)
    v
ci-shell (prompt_toolkit REPL)
    |-- Command Router
    |   |-- Shell commands  --> InvokeCodeInterpreter(executeCommand)
    |   |-- upload/push     --> InvokeCodeInterpreter(writeFile) or session file API
    |   |-- download/pull   --> InvokeCodeInterpreter(readFile) + local write
    |   |-- session mgmt    --> StartSession / StopSession / ListSessions
    |   '-- exit/kill       --> StopCodeInterpreterSession
    |-- Session Manager
    |   |-- Create/resume/kill sessions
    |   |-- Track state in ~/.config/ci-shell/sessions.json
    |   '-- Handle expiry + auto-resume
    '-- AWS Client (boto3)
        |-- AgentCore Code Interpreter client
        |-- Credential chain (profiles, SSO, env vars)
        '-- Retry logic with exponential backoff
    | API calls
    v
AWS AgentCore Code Interpreter
    | execution in sandbox
    v
Results returned --> parsed --> displayed as terminal output
```

## Prior Art

| Tool | Relevance | Key Takeaway |
|------|-----------|-------------|
| code-interpreter-mcp-server | HIGH | Shows exact AgentCore API patterns; 10 tools; session lifecycle |
| AWS SSM Session Manager | HIGH | Architectural blueprint for interactive remote sessions |
| bedrock-agentcore SDK (Python) | MEDIUM | For deploying agents TO AgentCore, not using CI directly; no CI client code |
| IPython / pgcli | MEDIUM | REPL patterns: history, completion, syntax highlighting |
| docker exec / kubectl exec | MEDIUM | UX patterns for remote command execution |

## Confidence Assessment

| Area | Level | Gap |
|------|-------|-----|
| Python stack choice | HIGH | None |
| CLI UX patterns | HIGH | None |
| AgentCore direct API surface | LOW | boto3 client name unknown; tool enumeration incomplete |
| Session lifecycle behavior | MEDIUM | TTL mechanics need validation |
| File transfer mechanics | MEDIUM | Base64 encoding confirmed; exact tool methods unclear |
| Error/edge cases | LOW | Session expiry mid-command, rate limits undocumented |

## Recommended Phase Structure

1. **Phase 1: Project Setup + API Discovery** — Package structure, discover boto3 client, minimal proof-of-concept (send command via executeCommand, get output)
2. **Phase 2: Session Lifecycle** — Create, resume, kill sessions; local state persistence; expiry detection
3. **Phase 3: Interactive Shell** — prompt_toolkit REPL with history, completion, signal handling, rich output
4. **Phase 4: File Operations** — Upload/download files, list workspace contents, progress bars
5. **Phase 5: Polish & Distribution** — Error recovery, config profiles, pip package, tests, docs

**Phase ordering rationale:**
- API discovery MUST come first (biggest unknown, blocks everything)
- Session management before shell (need working backend)
- Shell before file ops (core experience first)
- Polish last (cross-cutting concerns)

## Open Questions for Phase 1

1. What is the exact boto3 client name for AgentCore Code Interpreter?
2. What are the method signatures for `InvokeCodeInterpreter`?
3. What tools are available beyond `executeCommand` and `readFile`?
4. How does session TTL actually work (idle timeout vs fixed window)?
5. What's the response format for `executeCommand` (stdout, stderr, exit code)?
6. Do files persist across invocations within the same session?

---
*Research completed: 2026-02-19*
*Ready for roadmap: yes*
