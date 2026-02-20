# Phase 4: File Operations - Context

**Gathered:** 2026-02-20
**Status:** Ready for planning

<domain>
## Phase Boundary

Transfer files between local machine and Code Interpreter environment using the `writeFiles` / `readFiles` API tools. Upload and download commands work both inside the REPL and as CLI subcommands. No push/pull naming — use `upload`/`download` consistently.

</domain>

<decisions>
## Implementation Decisions

### Upload/download UX
- Default upload destination: CI working directory with same filename (`upload ./data.csv` → `data.csv` in CI CWD)
- Default download destination: current local directory (`download results.csv` → `./results.csv`)
- Overwrite behavior: prompt for confirmation if destination file exists ("results.csv exists. Overwrite? [y/N]")
- Glob/wildcard patterns supported: `upload *.py` expands and uploads all matching files
- Commands are `upload` and `download` — no push/pull naming

### Size limits and errors
- API payload limit is 100 MB (not 10 MB as originally researched)
- CI disk size: 10 GB per session
- Invocations per second: 3 per session
- Client-side size limit: Claude's discretion based on base64 overhead math (binary files add ~33%)
- Binary files: Claude's discretion on handling (base64 encode transparently vs text-only with guidance)
- Partial failure on glob uploads: continue uploading remaining files, then show summary ("3/5 uploaded, 2 failed: [list]")

### REPL vs CLI parity
- `upload`/`download` work both inside the REPL and as CLI subcommands
- CLI usage: `ci-shell upload ./file.py [remote-path]` — auto-creates/resumes session, transfers, exits
- No separate push/pull commands — single set of commands for both contexts
- No special `files` or `remote-ls` command — `ls` in the REPL already works via `executeCommand`

### API tools for file operations
- `writeFiles`: `{content: [{path: "...", text: "..."}]}` — upload files as text content
- `readFiles`: `{paths: ["..."]}` — download file content
- `removeFiles`: `{paths: ["..."]}` — delete remote files (if needed)
- `listFiles`: `{directoryPath: ""}` — list remote files (available but `ls` via executeCommand is preferred)

### Claude's Discretion
- Progress bar implementation (Rich or click-based)
- Client-side size limit calculation accounting for base64 overhead
- Binary file handling strategy (base64 encode + decode script, or text-only with clear error)
- How to handle file content in readFiles response (text extraction, encoding detection)
- Whether to batch multiple small files into a single writeFiles call or send individually

</decisions>

<specifics>
## Specific Ideas

- Should feel like scp — `upload local-file remote-path` and `download remote-path local-path`
- Glob expansion makes batch operations convenient without scripting
- CLI subcommand mode (`ci-shell upload`) enables scripting file transfers in CI pipelines

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 04-file-operations*
*Context gathered: 2026-02-20*
