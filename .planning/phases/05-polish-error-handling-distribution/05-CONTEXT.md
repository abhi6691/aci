# Phase 5: Polish, Error Handling & Distribution - Context

**Gathered:** 2026-02-20
**Status:** Ready for planning

<domain>
## Phase Boundary

ci-shell handles failure modes gracefully and is ready for team distribution. This phase hardens existing functionality (session expiry, credential errors, throttling, network errors) and packages the tool for PyPI. No new features -- only resilience and distribution.

</domain>

<decisions>
## Implementation Decisions

### Error message style
- All user-facing errors use click.echo to stderr (consistent with existing pattern)
- Actionable errors: state what went wrong + what to do about it (e.g., "AWS credentials not found. Run 'aws configure' or set AWS_PROFILE")
- No raw tracebacks -- catch and translate boto3/botocore exceptions into plain language
- Prefix errors with "Error: " for clarity (already established in Phase 1)

### Session expiry recovery
- Detect ExpiredTokenException or session-not-found errors during any API call
- In REPL: print message and auto-create new session, then retry the failed command (zero ceremony)
- In CLI (exec/upload/download): print message, auto-create, retry once
- Show "Session expired. Creating new session..." on stderr
- No prompt/confirmation needed -- just recover transparently

### Retry and backoff behavior
- Retry on HTTP 429 (throttling) and 5xx (transient server errors)
- Exponential backoff: 1s, 2s, 4s (3 retries max)
- Show "Retrying... (attempt 2/3)" on stderr during retries
- No retry on 4xx (client errors) except 429
- Configurable via config.json: max_retries (default 3), but not via CLI flags

### Network error handling
- Catch ConnectionError, TimeoutError, EndpointConnectionError from botocore
- Message: "Connection failed. Check your network and try again."
- No automatic retry on network errors (user's network may be down)
- In REPL: return to prompt after error (don't crash)
- In CLI: exit with code 2 (system error)

### Distribution packaging
- PyPI package name: ci-shell (or ci_shell if taken)
- pyproject.toml already has basics; add classifiers, URLs, long_description from README
- README.md: installation, quick start, configuration, usage examples
- Version from src/ci_shell/__init__.py (already exists as 0.1.0)
- Bump to 1.0.0 for release
- Entry point already configured: ci-shell = ci_shell.cli:main

### Exit codes (formalize existing)
- 0: success
- 1: user/command error (bad input, file not found, missing config)
- 2: system error (AWS auth failure, network error, API error)
- Already partially implemented; standardize across all commands

### Claude's Discretion
- Exact retry timing and jitter implementation
- README structure and depth
- Whether to add a --no-retry flag
- PyPI classifiers selection
- Whether to add a CHANGELOG.md

</decisions>

<specifics>
## Specific Ideas

- Session expiry should be invisible when possible -- the user typed a command, they want output, not an error message about sessions
- Error messages should feel like a helpful colleague, not a stack trace
- The tool should work in CI pipelines (no interactive prompts in non-TTY mode)
- Exit codes matter for scripting -- 0/1/2 convention from Phase 1 should be enforced everywhere

</specifics>

<deferred>
## Deferred Ideas

None -- discussion stayed within phase scope

</deferred>

---

*Phase: 05-polish-error-handling-distribution*
*Context gathered: 2026-02-20*
