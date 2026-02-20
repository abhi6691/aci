# Project Research Summary

**Project:** Code Interpreter Shell (ci-shell)
**Domain:** AWS CLI wrapper for interactive code execution
**Researched:** 2026-02-19
**Confidence:** MEDIUM-HIGH

## Executive Summary

ci-shell is an interactive CLI tool that wraps AWS Bedrock AgentCore Code Interpreter, transforming manual API invocations into a terminal-like experience. Research across four streams reveals a clear implementation path: Python with boto3, prompt_toolkit for rich terminal UX, and Click for CLI structure. The AWS Code Interpreter API is accessed via the bedrock-agent-runtime client using agent invocation patterns rather than direct tool calls - a critical architectural finding that shapes the entire design.

The recommended approach follows AWS CLI v2 patterns: Python-based implementation distributed via pip/Homebrew, XDG-compliant configuration in ~/.config/ci-shell/, and JSON session state storage. Key precedents exist in AWS SSM Session Manager (for session lifecycle patterns) and the code-interpreter-mcp-server project (which demonstrates the exact API usage patterns we need). The technology stack is proven and de-risked: boto3 for AWS integration, prompt_toolkit for interactive shells (used by IPython and pgcli), and Click for command parsing.

Critical risks center on API surface uncertainty: AWS Bedrock Code Interpreter is invoked through agent orchestration rather than direct tool APIs, meaning we prompt the agent with natural language or code rather than calling discrete executeCommand/readFile functions. Session expiry (8-hour hard limit), file size constraints (10MB input, 1MB output per file), and the 25 concurrent session limit per account are service-imposed constraints requiring graceful handling. Mitigation strategies include automatic session recreation on expiry, clear error messages with actionable guidance, and exponential backoff retry logic for transient failures.

## Key Findings

### Recommended Stack

**Core finding:** Python with boto3 is the clear choice for AWS SDK integration, terminal handling libraries, and distribution ease. Research comparing Python, Node.js, and Bash shows Python provides the best balance of mature AWS SDK (boto3 with 300+ services), rich terminal libraries (prompt_toolkit for syntax highlighting/history/completion), and standard distribution via pip/PyPI.

**Core technologies:**
- **Python 3.9+**: Language choice — proven by AWS CLI v2 itself being Python-based, mature boto3 SDK, excellent terminal libraries (prompt_toolkit), strong testing ecosystem (pytest/moto)
- **boto3 (bedrock-agent-runtime)**: AWS API access — comprehensive service coverage, native Python exceptions, credential chain integration, streaming response support, superior to subprocess AWS CLI calls
- **prompt_toolkit**: Interactive shell — production-grade (powers IPython, pgcli), syntax highlighting, multi-line editing, history with incremental search, tab completion, cross-platform
- **Click**: CLI framework — decorator-based commands, automatic help generation, option prompts, standard in Python CLI ecosystem
- **Rich**: Output formatting — styled text, tables, progress bars, syntax highlighting, integrates cleanly with prompt_toolkit

**Critical version requirements:**
- Python 3.9+ (boto3 support; note 3.9 EOL April 2026)
- boto3 latest (for bedrock-agent-runtime client)
- prompt_toolkit 3.x (for modern terminal features)

### Expected Features

AWS Bedrock Code Interpreter is NOT a direct invocation API like Anthropic's native implementation. Instead, it operates through agent orchestration: you create an agent with the `AMAZON.CodeInterpreter` parent action group signature, then invoke the agent with natural language or code. The agent's orchestration layer decides when to execute code.

**Must have (table stakes):**
- **Session management** — create/resume/kill sessions with 8-hour lifespan (AWS service constraint)
- **Interactive command execution** — type Python code, see stdout/stderr streamed back in real-time
- **Command history** — persistent across sessions, reverse search (Ctrl+R), fish-style auto-suggestions
- **Session state persistence** — reconnect to existing sessions within 8-hour window, track session metadata locally
- **AWS credential chain support** — respect standard boto3 credential resolution (env vars, ~/.aws/credentials, IAM roles, SSO)

**Should have (competitive):**
- **File transfer** — upload local files (max 10MB total per session), download generated outputs (max 1MB per file)
- **Syntax highlighting** — real-time highlighting as user types Python code (via Pygments)
- **Tab completion** — command names, Python keywords, session-specific suggestions
- **Multi-line editing** — Emacs/Vi key bindings, edit complex code blocks comfortably
- **Graceful error recovery** — auto-recreate sessions on expiry, exponential backoff on throttling, clear error messages with actionable guidance
- **Progress indicators** — show upload/download progress, long-running command feedback
- **Multiple profiles** — switch between dev/prod Code Interpreter instances

**Defer (v2+):**
- **Multi-session multiplexing** — manage multiple concurrent sessions like tmux (stated out-of-scope in PROJECT.md, deferred complexity)
- **Standalone binary distribution** — PyInstaller-based executables (40-60MB, per-platform builds, defer until pip distribution proves insufficient)
- **Advanced code intelligence** — IPython-style object introspection (?, ??), magic commands (%time, %debug), session logging (nice-to-have, not essential)
- **Custom environment setup** — package pre-installation, persistent workspace configuration (AWS service limitations unclear)

### Architecture Approach

The architecture follows AWS SSM Session Manager patterns: a CLI wrapper that manages session lifecycle locally while communicating with a remote service via boto3. Sessions are created via `invoke_inline_agent()` with the `AMAZON.CodeInterpreter` parent action group, executed via streaming `invoke_agent()` calls, and tracked locally in JSON files for resume capability.

**Major components:**
1. **CLI Layer (Click)** — command parsing, option handling, entry point for `ci-shell [command] [options]`, integrates with click-repl for interactive mode
2. **REPL Engine (prompt_toolkit)** — interactive shell loop, syntax highlighting, history management, multi-line editing, tab completion, signal handling (Ctrl+C, Ctrl+D)
3. **Session Manager** — create/resume/kill sessions, track state in ~/.config/ci-shell/sessions.json, validate expiry (8-hour limit), map user-friendly session names to AWS session IDs
4. **AWS Client Wrapper (boto3)** — bedrock-agent-runtime client, invoke_inline_agent() for session creation, invoke_agent() for code execution, event stream processing (chunk/trace/files events), credential chain resolution, retry logic with exponential backoff
5. **Response Processor** — parse event stream from boto3, separate agent response text (chunk events), execution output (orchestrationTrace.observation.codeInterpreterInvocationOutput), generated files (files events), display formatted output via Rich console
6. **Configuration Manager** — load config from ~/.config/ci-shell/config.json (XDG-compliant), environment variable overrides (CI_SHELL_PROFILE, AWS_PROFILE), support multiple profiles (dev/prod), precedence: CLI flags > env vars > config file > defaults

**Key patterns:**
- **Session lifecycle**: Follow SSM pattern — create session on first command, persist session ID locally, reconnect on subsequent invocations, auto-recreate on expiry
- **Event-driven output**: AWS returns EventStream with multiple event types (trace, chunk, files), parse and route each event type to appropriate handler
- **Credential delegation**: Never store AWS credentials, rely entirely on boto3's standard credential chain (env vars, ~/.aws/credentials, IAM roles)
- **Configuration precedence**: CLI flags override env vars override config file override defaults (AWS CLI pattern)

### Critical Pitfalls

1. **Misunderstanding the invocation model** — AWS Code Interpreter is NOT directly invoked like Anthropic's tool. You must create an agent with `AMAZON.CodeInterpreter` as a parent action group, then invoke the agent. The agent's orchestration decides when to run code. Direct tool enumeration (executeCommand, readFile) is NOT exposed. Mitigation: Use `invoke_inline_agent()` to avoid pre-creating agents, structure prompts as natural language ("Execute this Python code: ...") or direct code strings, let agent orchestration handle tool selection.

2. **Session expiry handling** — 8-hour session lifespan is a hard AWS constraint. Sessions expire silently, resulting in 404/401 errors on subsequent invocations. Mitigation: Track expiry timestamp locally (created_at + 8 hours), check before each invocation, auto-create new session with user notification ("Session expired. Creating new session..."), implement auto_resume preference for silent recreation.

3. **File size constraints** — 10MB total input per session, 1MB per output file, 5 files max per request. Exceeding limits causes ValidationException. Mitigation: Validate file sizes before upload, suggest S3 alternative for large files (S3 URI input supported), chunk large downloads if possible, display clear error messages with actual vs. limit sizes.

4. **Event stream parsing complexity** — Response is an EventStream with multiple event types (trace, chunk, files, returnControl, exceptions). Each event type has nested structures. executionOutput contains stdout, executionError contains failures, but no explicit exit codes or stderr separation. Mitigation: Build robust event parser with type checking, gracefully handle unexpected event types, log raw events in debug mode for troubleshooting, test against various code execution scenarios (success, error, timeout, file generation).

5. **Streaming vs. polling model** — API returns streaming responses, not synchronous request-response. boto3 client returns EventStream iterator that yields events as they arrive. Long-running code continues streaming output. Mitigation: Use boto3's event stream iteration (`for event in response['completion']`), implement non-blocking I/O with progress indicators, handle stream interruption (network failure, timeout), buffer output for display vs. raw streaming trade-off.

6. **Credential chain complexity** — boto3's credential resolution order is complex (env vars > config file > IAM role > SSO > IMDS). Users may have multiple AWS profiles, SSO sessions that expire, or missing credentials. Mitigation: Provide clear error messages ("AWS credentials not found. Run 'aws configure' or set AWS_PROFILE"), support --profile flag and AWS_PROFILE env var, test with various credential configurations (env vars, ~/.aws/credentials, SSO), never store or log credentials.

7. **Rate limiting and quotas** — 25 concurrent sessions per account, undocumented API rate limits, ThrottlingException on rapid invocations. Mitigation: Implement exponential backoff with jitter, detect ThrottlingException and retry automatically, warn users on session limit approach (track active sessions), provide throttling status messages ("Rate limited. Waiting 30s...").

## Implications for Roadmap

Based on research, suggested phase structure prioritizes proving the core invocation model early (due to API uncertainty), then layering interactive UX and file operations:

### Phase 1: Core Session & Invocation (Proof of Concept)
**Rationale:** The invocation model is the primary uncertainty. Must validate that `invoke_inline_agent()` with `AMAZON.CodeInterpreter` parent action group works as expected, understand event stream structure, and confirm response parsing before investing in rich UX.

**Delivers:**
- Basic CLI: `ci-shell execute <code>` runs Python code and displays output
- Session creation via `invoke_inline_agent()` with Code Interpreter action group
- Event stream parsing (extract executionOutput from orchestrationTrace)
- Simple output display (stdout/stderr to console)
- Session state persistence (JSON file in ~/.config/ci-shell/)

**Addresses:**
- Must-have: Session management (create), command execution
- Pitfall: Validate invocation model, confirm event stream structure

**Stack:**
- Python 3.9+, boto3 bedrock-agent-runtime client, Click for CLI
- JSON file storage for session state

**Research flag:** None — API surface validated in api-surface.md, sufficient to proceed.

### Phase 2: Interactive REPL
**Rationale:** Once invocation is proven, layer on the rich terminal experience that differentiates ci-shell from manual boto3 scripts. Interactive shell is the core user value proposition.

**Delivers:**
- `ci-shell` command launches interactive REPL
- prompt_toolkit integration (syntax highlighting, multi-line editing)
- Command history with incremental search (Ctrl+R)
- Session resume (detect existing session, prompt to reconnect)
- Signal handling (Ctrl+C, Ctrl+D, graceful exit)

**Addresses:**
- Must-have: Interactive command execution, command history, session resume
- Should-have: Syntax highlighting, multi-line editing, tab completion (basic)

**Uses:**
- prompt_toolkit for REPL engine
- Click + click-repl integration
- Rich for styled output (colors, formatting)

**Research flag:** None — CLI patterns well-documented in cli-patterns.md, prompt_toolkit usage clear.

### Phase 3: Error Recovery & Polish
**Rationale:** Session expiry and API errors are inevitable. Before adding features, ensure the core experience is robust and user-friendly.

**Delivers:**
- Auto-detect session expiry, recreate session with user notification
- Exponential backoff retry for throttling/timeouts
- Clear error messages with actionable guidance (e.g., "Run 'aws configure'")
- Exit codes for automation (0=success, 1=user error, 2=system error)
- Configuration precedence (CLI flags > env vars > config file)

**Addresses:**
- Pitfall: Session expiry handling, credential chain complexity, rate limiting
- Should-have: Graceful error recovery

**Implements:**
- SessionManager with expiry tracking
- ConfigManager with precedence resolution
- Retry logic with tenacity library

**Research flag:** None — Error patterns identified in api-surface.md and ARCHITECTURE.md.

### Phase 4: File Transfer
**Rationale:** File operations are a distinct feature set with size validation and S3 integration. Add after core stability proven.

**Delivers:**
- `upload <local> <remote>` command with progress bar
- `download <remote> <local>` command with progress bar
- File size validation (10MB input limit, 1MB output limit)
- S3 URI support for large files (bypass 10MB inline limit)
- REPL commands (`:upload`, `:download` for in-shell usage)

**Addresses:**
- Should-have: File transfer, progress indicators
- Pitfall: File size constraints

**Uses:**
- Rich progress bars (Progress, BarColumn, TimeRemainingColumn)
- boto3 S3 integration for large files

**Research flag:** MEDIUM — File path resolution unclear from docs ("How are uploaded files accessed in Python code? By name? By path?"). May need experimentation during phase planning.

### Phase 5: Distribution & Docs
**Rationale:** Ship to users once core features stable.

**Delivers:**
- Publish to PyPI (`pip install ci-shell`)
- Create Homebrew formula (`brew install ci-shell`)
- README with quickstart, configuration guide
- Command reference documentation
- Example workflows (data analysis, automation)

**Addresses:**
- Out-of-scope (initially): Shareable/configurable (now supported via profiles)

**Research flag:** None — Distribution patterns clear from ARCHITECTURE.md.

### Phase Ordering Rationale

- **Phase 1 first**: API invocation model is the biggest uncertainty. Validate early to avoid rework. If agent orchestration doesn't work as expected, entire architecture changes.
- **Phase 2 second**: Interactive UX is the core value prop, but depends on proven invocation. No point building rich REPL if underlying API doesn't work.
- **Phase 3 before Phase 4**: Stability and error handling must be solid before adding complexity (file operations). Session expiry will impact all users, file transfer is optional.
- **Phase 4 before Phase 5**: Don't publish until feature set complete. File transfer is a key differentiator vs. manual boto3 scripts.
- **Phase 5 last**: Distribution requires stable, documented product. Premature publishing creates support burden.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 4 (File Transfer):** File path resolution unclear — how are uploaded files accessed in code? By name? By path? What's the sandbox filesystem structure? Requires testing with real Code Interpreter instance.

Phases with standard patterns (skip research-phase):
- **Phase 1:** boto3 usage well-documented, Click CLI patterns standard
- **Phase 2:** prompt_toolkit extensively documented, IPython/pgcli as references
- **Phase 3:** Error handling patterns general Python/AWS best practices
- **Phase 5:** PyPI/Homebrew distribution well-established

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | boto3, prompt_toolkit, Click all well-documented with production precedents (AWS CLI v2, IPython, pgcli) |
| Features | MEDIUM | Must-have features clear from PROJECT.md and API capabilities, but some constraints (session limit, file sizes) require validation |
| Architecture | HIGH | Clear patterns from SSM Session Manager, MCP server precedent demonstrates exact API usage, component boundaries well-defined |
| API Surface | MEDIUM | API invocation model validated via documentation and MCP server source, but response structure and error cases need hands-on testing |

**Overall confidence:** MEDIUM-HIGH

Research provides clear implementation path with proven technology choices. Primary uncertainty is AWS Code Interpreter API behavior details (exact event stream structure, file access patterns, error scenarios), but architecture is robust enough to adapt as these details emerge during implementation.

### Gaps to Address

- **File path resolution**: How are uploaded files accessed in Python code? Documentation doesn't specify if files appear at specific paths (e.g., `/tmp/filename`) or need explicit reference. Mitigation: Test during Phase 4 planning with real Code Interpreter instance.

- **Package installation capabilities**: Can code install packages at runtime (`pip install`)? What packages are pre-installed? Documentation silent on sandbox environment details. Mitigation: Document via experimentation, update user guidance accordingly. Not blocking for MVP.

- **Execution timeout values**: Default and maximum timeout for code execution not documented. `executionTimeout` boolean flag exists but threshold unclear. Mitigation: Test with long-running code during Phase 1, document observed behavior.

- **Stdout/stderr separation**: Documentation shows `executionOutput` (stdout) and `executionError` (errors), but unclear if stderr is separate or merged. No explicit exit codes. Mitigation: Test during Phase 1, may need to infer exit status from presence/absence of executionError.

- **Networking capabilities**: Can executed code make outbound network requests? Rate limits on external API calls? Mitigation: Test during Phase 1 if relevant to target use cases (data fetching). Document limitations.

- **Persistent storage across invocations**: Do files written during one invocation persist for the next invocation in the same session? Mitigation: Test during Phase 4, critical for multi-step workflows.

- **moto AWS service coverage**: moto may not support bedrock-agent-runtime API yet for mocking. Mitigation: Use unittest.mock as fallback for boto3 client mocking, monitor moto releases for Bedrock support.

## Sources

### Primary (HIGH confidence)
- **AWS Bedrock Agent Runtime API Reference** — API structure, invoke methods, session management, event stream format, error codes
  - https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeAgent.html
  - https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeInlineAgent.html
  - https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_SessionState.html
  - https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_CodeInterpreterInvocationOutput.html
  - https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_ResponseStream.html

- **boto3 documentation** — Session management, credential chain, botocore.config.Config, client usage patterns
  - https://docs.aws.amazon.com/boto3/latest/guide/session.html
  - https://docs.aws.amazon.com/boto3/latest/guide/configuration.html

- **prompt_toolkit documentation** — PromptSession, FileHistory, syntax highlighting, key bindings, auto-suggestions
  - https://python-prompt-toolkit.readthedocs.io/

- **Click documentation** — Command structure, option parsing, testing utilities
  - https://click.palletsprojects.com/

- **Python standard library** — cmd, readline, signal, tempfile, sqlite3
  - https://docs.python.org/3/library/cmd.html
  - https://docs.python.org/3/library/signal.html
  - https://docs.python.org/3/library/tempfile.html

### Secondary (MEDIUM confidence)
- **code-interpreter-mcp-server** (GitHub: jariy17/code-interpreter-mcp-server) — Direct precedent showing API usage patterns, session management, tool enumeration (though MCP-specific)

- **AWS SSM Session Manager documentation** — Session lifecycle patterns, stdio streaming model, plugin architecture for inspiration
  - https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html

- **AWS CLI source code** (GitHub: aws/aws-cli) — Customization patterns, configure command, credential precedence
  - https://github.com/aws/aws-cli/blob/v2/awscli/customizations/configure/configure.py

- **IPython** (GitHub: ipython/ipython) — REPL patterns, history management, magic commands (inspiration, not direct integration)

- **pgcli** (GitHub: dbcli/pgcli) — prompt_toolkit usage in production CLI, syntax highlighting, completion

### Tertiary (LOW confidence, needs validation)
- **CLI Guidelines** (clig.dev) — General CLI UX best practices, error message guidance (not ci-shell specific)

- **XDG Base Directory Specification** (attempted freedesktop.org, redirect failed) — Config location standards (observed from gh CLI instead)

---
*Research completed: 2026-02-19*
*Ready for roadmap: yes*
