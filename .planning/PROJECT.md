# Code Interpreter Shell (ci-shell)

## What This Is

A CLI tool that provides an interactive shell experience on top of AWS AgentCore Code Interpreter. Instead of manually creating sessions and formatting invoke commands through the AWS CLI, users get a terminal-like interface — type commands, see output, transfer files — as if SSH'd into a remote machine running on Code Interpreter.

## Core Value

Typing a command into ci-shell and seeing the output should feel identical to typing it into a local terminal. Zero ceremony between "I want to run something" and running it.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Interactive shell with command prompt, stdout/stderr output, and command history
- [ ] Automatic session creation on a specified Code Interpreter (no manual setup)
- [ ] Session suspend/resume — reconnect to an existing session within its 8-hour lifespan
- [ ] Explicit session kill — close session permanently, no reuse
- [ ] Push local files into Code Interpreter environment (like scp upload)
- [ ] Pull files from Code Interpreter to local machine (like scp download)
- [ ] Discover and expose all available invoke API tools (executeCommand, readFile, and others)
- [ ] Shareable — configurable for different users/teams, not hardcoded to one person

### Out of Scope

- GUI or web interface — this is a terminal tool
- Multi-session multiplexing (tmux-style) — one session at a time per shell instance
- Modifying Code Interpreter itself — we wrap the existing APIs, not extend them

## Context

- AgentCore Code Interpreter is accessed via standard AWS Bedrock CLI (`create-code-interpreter-session`, `invoke-code-interpreter`)
- Code Interpreter sessions last 8 hours, after which they expire
- The user has persistent Code Interpreter instances (same CI ID reused across sessions)
- The invoke API has multiple tools (executeCommand, readFile, likely others) — full surface needs discovery
- The invoke response format includes structured output that needs parsing for clean terminal display
- Target audience is developers who experiment with Code Interpreter frequently and want less friction

## Constraints

- **API dependency**: Must work with existing AgentCore/Bedrock APIs as-is — no server-side changes
- **Auth**: Must use standard AWS credential chain (profiles, SSO, env vars)
- **Session limits**: 8-hour session lifespan is a hard constraint from the service
- **Shareability**: Configuration (CI ID, AWS region, profile) must be externalizable, not baked in

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Interactive shell as primary interface | User's core need is terminal-like experience for experimentation | — Pending |
| Wrap existing Bedrock CLI/SDK rather than direct API calls | Leverage existing auth and API surface | — Pending |
| Language/framework TBD | Need research to determine best fit (Python/boto3 likely, but shell scripting could suffice) | — Pending |

---
*Last updated: 2026-02-19 after initialization*
