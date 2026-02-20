# Phase 4: File Operations - Research

**Researched:** 2026-02-19
**Domain:** File transfer between local machine and Code Interpreter via writeFiles/readFiles API tools
**Confidence:** HIGH

## Summary

Phase 4 adds file upload and download capabilities to ci-shell. The existing `AgentCoreClient._invoke` method already supports arbitrary tool invocations via `invoke_code_interpreter`, so file operations use the same pattern as `executeCommand` but with `writeFiles` and `readFiles` tool names.

The core architecture is straightforward: read local files, base64-encode binary content (or pass text directly), send via `writeFiles` tool, and parse the response. Downloads reverse this: invoke `readFiles` with paths, extract content from the response. The main complexity lies in binary file handling, progress indication for larger files, and glob expansion for batch uploads.

**Primary recommendation:** Add `write_files` and `read_files` methods to `AgentCoreClient`, create a `FileTransferManager` class for orchestration (size validation, encoding, progress, glob expansion), and wire into both REPL commands and CLI subcommands.

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Default upload destination: CI working directory with same filename (`upload ./data.csv` -> `data.csv` in CI CWD)
- Default download destination: current local directory (`download results.csv` -> `./results.csv`)
- Overwrite behavior: prompt for confirmation if destination file exists ("results.csv exists. Overwrite? [y/N]")
- Glob/wildcard patterns supported: `upload *.py` expands and uploads all matching files
- Commands are `upload` and `download` -- no push/pull naming
- API payload limit is 100 MB (not 10 MB as originally researched)
- CI disk size: 10 GB per session
- Invocations per second: 3 per session
- `upload`/`download` work both inside the REPL and as CLI subcommands
- CLI usage: `ci-shell upload ./file.py [remote-path]` -- auto-creates/resumes session, transfers, exits
- No separate push/pull commands -- single set of commands for both contexts
- No special `files` or `remote-ls` command -- `ls` in the REPL already works via `executeCommand`
- `writeFiles`: `{content: [{path: "...", text: "..."}]}` -- upload files as text content
- `readFiles`: `{paths: ["..."]}` -- download file content
- `removeFiles`: `{paths: ["..."]}` -- delete remote files (if needed)
- `listFiles`: `{directoryPath: ""}` -- list remote files (available but `ls` via executeCommand is preferred)
- Partial failure on glob uploads: continue uploading remaining files, then show summary ("3/5 uploaded, 2 failed: [list]")

### Claude's Discretion
- Progress bar implementation (Rich or click-based)
- Client-side size limit calculation accounting for base64 overhead
- Binary file handling strategy (base64 encode + decode script, or text-only with clear error)
- How to handle file content in readFiles response (text extraction, encoding detection)
- Whether to batch multiple small files into a single writeFiles call or send individually

### Deferred Ideas (OUT OF SCOPE)
None -- discussion stayed within phase scope
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| FILE-01 | User can upload a local file to the Code Interpreter environment | writeFiles tool via invoke_code_interpreter; FileTransferManager.upload() |
| FILE-02 | User can download a file from the Code Interpreter environment to local machine | readFiles tool via invoke_code_interpreter; FileTransferManager.download() |
| FILE-03 | File transfers show progress indication | click.progressbar for simple progress; no external dependency needed |
| FILE-04 | File size limits are validated before upload (with clear error message) | Client-side validation before API call; 100MB payload limit with base64 overhead |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| click | >=8.0.0 | CLI subcommands + progress bars | Already in project; click.progressbar built-in |
| pathlib | stdlib | Path manipulation, glob expansion | Python standard library; already used in project |
| base64 | stdlib | Binary file encoding/decoding | Python standard library; standard for binary-over-text |
| glob | stdlib | Wildcard file expansion | Python standard library; `pathlib.Path.glob()` preferred |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| mimetypes | stdlib | Detect binary vs text files | When deciding encoding strategy |
| os.path | stdlib | File size checking | Pre-upload validation |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| click.progressbar | Rich progress | Rich adds dependency; click already in project and sufficient |
| pathlib.glob | glob module | pathlib.glob is more Pythonic, already used in codebase |

**Installation:** No new dependencies needed. All required libraries are either stdlib or already in pyproject.toml.

## Architecture Patterns

### Recommended Module Structure
```
src/ci_shell/
├── agentcore.py          # Add write_files(), read_files() methods
├── file_transfer.py      # NEW: FileTransferManager orchestration
├── cli.py                # Add upload/download CLI subcommands
└── repl.py               # Add upload/download REPL command routing
```

### Pattern 1: FileTransferManager as Orchestration Layer
**What:** A class that coordinates local file I/O, validation, encoding, API calls, and progress display
**When to use:** All file transfer operations (upload, download, glob batch)
**Example:**
```python
class FileTransferManager:
    def __init__(self, client: AgentCoreClient, session_id: str):
        self._client = client
        self._session_id = session_id

    def upload(self, local_path: Path, remote_path: str = None,
               overwrite_check: bool = True) -> TransferResult:
        """Upload a single file to CI environment."""
        # 1. Validate file exists and check size
        # 2. Determine encoding (text vs base64)
        # 3. Read and encode file content
        # 4. Call client.write_files()
        # 5. Return result

    def upload_glob(self, pattern: str, remote_dir: str = None) -> list[TransferResult]:
        """Expand glob and upload matching files."""
        # 1. Expand glob pattern
        # 2. Filter out directories
        # 3. Upload each file, collecting results
        # 4. Return summary (success/fail per file)

    def download(self, remote_path: str, local_path: Path = None,
                 overwrite_check: bool = True) -> TransferResult:
        """Download a file from CI environment."""
        # 1. Call client.read_files()
        # 2. Detect encoding (text vs base64)
        # 3. Write to local path
        # 4. Return result
```

### Pattern 2: Extending AgentCoreClient for File Tools
**What:** Add file-specific methods to the existing client, following the same pattern as execute_command/execute_code
**When to use:** All file API calls
**Example:**
```python
# In agentcore.py
def write_files(self, session_id: str, files: list[dict]) -> CommandResult:
    """Write files to CI environment.

    Args:
        session_id: Active session ID.
        files: List of {path: str, text: str} dicts.
    """
    return self._invoke(session_id, "writeFiles", {"content": files})

def read_files(self, session_id: str, paths: list[str]) -> CommandResult:
    """Read files from CI environment.

    Args:
        session_id: Active session ID.
        paths: List of remote file paths.
    """
    return self._invoke(session_id, "readFiles", {"paths": paths})
```

### Pattern 3: REPL Command Routing for Upload/Download
**What:** Extend _handle_input in InteractiveShell to recognize upload/download commands
**When to use:** REPL mode file operations
**Example:**
```python
# In repl.py _handle_input
if stripped.startswith("upload "):
    self._handle_upload(stripped[7:])
    return

if stripped.startswith("download "):
    self._handle_download(stripped[9:])
    return
```

### Pattern 4: Binary File Handling via Base64 + Decode Script
**What:** For binary files, base64-encode content, send as text via writeFiles, then decode on CI side
**When to use:** Non-text files (images, compiled files, archives)
**Example:**
```python
import base64

def _encode_file(self, path: Path) -> tuple[str, bool]:
    """Read file and return (content, is_binary)."""
    try:
        content = path.read_text(encoding='utf-8')
        return content, False
    except UnicodeDecodeError:
        raw = path.read_bytes()
        encoded = base64.b64encode(raw).decode('ascii')
        return encoded, True

# For binary: write base64 to temp file, then decode via executeCommand
# writeFiles({content: [{path: "/tmp/.ci_b64_upload", text: encoded}]})
# executeCommand("base64 -d /tmp/.ci_b64_upload > target_path && rm /tmp/.ci_b64_upload")
```

### Anti-Patterns to Avoid
- **Loading entire large file into memory at once:** Use chunked reading for files approaching the size limit
- **Silently overwriting existing files:** Always check and prompt (per user decision)
- **Swallowing partial failures in glob uploads:** Must report per-file success/failure
- **Using Rich for progress bars:** Adds unnecessary dependency; click.progressbar is sufficient
- **Sending binary content directly to writeFiles text field:** Will corrupt binary data; must base64-encode

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Glob expansion | Custom wildcard parser | `pathlib.Path.cwd().glob(pattern)` | Edge cases with nested globs, dotfiles |
| Progress bars | Custom terminal animation | `click.progressbar()` | Already a dependency; handles terminal width, ETA |
| Binary detection | Custom byte scanning | `try: read_text() except UnicodeDecodeError` | Python's codec handles all encoding edge cases |
| Base64 encoding | Custom encoding | `base64.b64encode/b64decode` | Standard, well-tested, handles padding correctly |
| File size formatting | Custom division | Click or simple `{size / 1024 / 1024:.1f} MB` | Keep it simple |

**Key insight:** The writeFiles API accepts text content only. Binary files must be base64-encoded and decoded on the CI side. This is a two-step operation (writeFiles + executeCommand) that the FileTransferManager should handle transparently.

## Common Pitfalls

### Pitfall 1: Base64 Overhead Exceeding Payload Limit
**What goes wrong:** A 75MB binary file becomes ~100MB after base64 encoding, potentially exceeding the 100MB API payload limit
**Why it happens:** Base64 adds ~33% overhead to binary data
**How to avoid:** Calculate effective size limit as `100MB / 1.34 ≈ 74.6MB` for binary files, validate BEFORE encoding
**Warning signs:** API returning payload-too-large errors on files well under 100MB

### Pitfall 2: readFiles Returning Base64 for Binary Content
**What goes wrong:** Downloaded file content may be base64-encoded in the API response, but treated as raw text
**Why it happens:** readFiles returns content as text; binary files may be base64-encoded in the response
**How to avoid:** Check for base64 encoding markers or attempt base64 decode, fall back to raw text
**Warning signs:** Downloaded binary files are corrupted or larger than expected

### Pitfall 3: Glob Pattern Expanding to Too Many Files
**What goes wrong:** `upload *` in a large directory attempts to upload hundreds of files
**Why it happens:** Unrestricted glob expansion; 3 invocations/second rate limit means 100 files = 33+ seconds
**How to avoid:** Cap glob expansion (e.g., max 50 files), show count and confirm before proceeding
**Warning signs:** Long-running uploads, rate limit errors

### Pitfall 4: Overwrite Prompt in Non-Interactive Mode
**What goes wrong:** CLI subcommand (`ci-shell upload`) blocks waiting for overwrite confirmation with no TTY
**Why it happens:** Overwrite check assumes interactive terminal
**How to avoid:** Add `--force` flag for CLI subcommands to skip confirmation; detect TTY for auto-behavior
**Warning signs:** CI pipeline hangs on file upload

### Pitfall 5: File Path Resolution Ambiguity
**What goes wrong:** `upload data.csv` doesn't know where CI working directory is; file may land in unexpected location
**Why it happens:** CI sandbox working directory isn't necessarily `/home/user` or `/workspace`
**How to avoid:** Use relative paths (writeFiles resolves relative to CI CWD); document that paths are relative to CI working directory
**Warning signs:** Files uploaded but not found when running commands

## Code Examples

### Upload a Text File
```python
# Read local file
content = Path("data.csv").read_text(encoding="utf-8")

# Send to CI via writeFiles
result = client.write_files(session_id, [
    {"path": "data.csv", "text": content}
])
# result.content_text contains confirmation or error
```

### Upload a Binary File (Base64 Strategy)
```python
import base64

raw = Path("image.png").read_bytes()
encoded = base64.b64encode(raw).decode("ascii")
remote_path = "image.png"
temp_path = f"/tmp/.ci_b64_{remote_path.replace('/', '_')}"

# Step 1: Write base64 content
client.write_files(session_id, [
    {"path": temp_path, "text": encoded}
])

# Step 2: Decode on CI side
client.execute_command(session_id,
    f"base64 -d {temp_path} > {remote_path} && rm {temp_path}")
```

### Download a File
```python
# Read from CI
result = client.read_files(session_id, ["results.csv"])
# result.content_text contains file content

# Write locally
Path("results.csv").write_text(result.content_text, encoding="utf-8")
```

### Click Progress Bar
```python
import click

files = list(Path.cwd().glob("*.py"))
with click.progressbar(files, label="Uploading") as bar:
    for f in bar:
        content = f.read_text()
        client.write_files(session_id, [
            {"path": f.name, "text": content}
        ])
```

### CLI Subcommand Pattern
```python
@main.command()
@click.argument("local_path", type=click.Path(exists=True))
@click.argument("remote_path", required=False, default=None)
@click.option("--force", is_flag=True, help="Overwrite without confirmation")
@click.pass_context
def upload(ctx, local_path, remote_path, force):
    """Upload a file to Code Interpreter."""
    # Auto-create/resume session
    # Validate size
    # Transfer file
    # Display result
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| invoke_inline_agent with LLM | invoke_code_interpreter direct | Phase 1-3 | No LLM needed for file ops; direct tool invocation |
| 10MB payload limit assumption | 100MB confirmed limit | Phase 4 research | Much larger files supported |

**Deprecated/outdated:**
- push/pull command naming: replaced by upload/download per user decision
- Separate CLI commands for REPL vs CLI: unified upload/download works in both

## Open Questions

1. **readFiles response format for binary files**
   - What we know: writeFiles accepts `{text: "..."}` field, suggesting text-only
   - What's unclear: Does readFiles return base64 for binary files, or raw text (potentially corrupted)?
   - Recommendation: Test with binary file in Phase 4 execution; implement base64 detection heuristic

2. **writeFiles path resolution**
   - What we know: Relative paths likely resolve to CI working directory
   - What's unclear: Exact CWD in the CI sandbox; whether absolute paths like `/tmp/file` work
   - Recommendation: Use relative paths by default; test absolute paths during execution

3. **readFiles content extraction from response**
   - What we know: invoke_code_interpreter returns event stream with structuredContent and content items
   - What's unclear: Exact response shape for readFiles (content in structuredContent vs content items?)
   - Recommendation: Parse both locations; log raw response on first use for debugging

## Sources

### Primary (HIGH confidence)
- Existing codebase: `agentcore.py` `_invoke` method and `_parse_stream` response parsing
- Existing codebase: `cli.py` subcommand patterns with Click
- CONTEXT.md: User decisions from /gsd:discuss-phase (API tool signatures, limits)

### Secondary (MEDIUM confidence)
- ROADMAP.md: Phase 4 deliverables and success criteria
- State file: Prior decisions from Phase 1-3 execution

### Tertiary (LOW confidence)
- readFiles/writeFiles exact response format (needs runtime validation)
- Binary file handling through base64 pipeline (needs testing)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - all stdlib/existing deps, well-understood patterns
- Architecture: HIGH - extends existing AgentCoreClient pattern, clear module structure
- Pitfalls: MEDIUM - binary handling and readFiles response format need runtime validation

**Research date:** 2026-02-19
**Valid until:** 2026-03-19 (stable domain, patterns unlikely to change)
