# Phase 4: File Operations - Research

**Researched:** 2026-02-20
**Domain:** File transfer between local machine and Code Interpreter via writeFiles/readFiles API tools
**Confidence:** HIGH

## Summary

Phase 4 adds upload and download capabilities to ci-shell, enabling scp-like file transfers between the local machine and the Code Interpreter environment. The implementation builds on the existing `AgentCoreClient._invoke` method, which already supports arbitrary `invoke_code_interpreter` tool invocations. Two new tools are used: `writeFiles` (for upload) and `readFiles` (for download), following the same streaming response pattern as `executeCommand`.

The architecture introduces a `FileTransferManager` orchestration class that handles local file I/O, size validation, binary/text detection, base64 encoding (for binary files), progress indication, glob expansion, and overwrite confirmation. The `writeFiles` API accepts text content only, so binary files require a two-step pipeline: base64-encode locally, send as text via `writeFiles`, then decode on the CI side via `executeCommand`. Downloads are simpler: `readFiles` returns content as text, which is written to the local filesystem. Both commands work identically inside the REPL and as CLI subcommands.

The API payload limit is 100 MB, but base64 encoding adds 33.3% overhead, yielding an effective binary file limit of approximately 74.6 MB. Text files can be up to 100 MB. The 3 invocations-per-second rate limit constrains batch uploads: a glob expanding to 50 files at 1 file/invocation (plus decode command for binary) would take 17-33 seconds. No new external dependencies are needed; `click.progressbar` (already in the project) handles progress, and `base64`/`pathlib`/`glob` are all stdlib.

**Primary recommendation:** Add `write_files()` and `read_files()` methods to `AgentCoreClient`, create a `FileTransferManager` class in `file_transfer.py` for orchestration, extend `InteractiveShell._handle_input` for REPL upload/download commands, and add `upload`/`download` CLI subcommands to `cli.py`.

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
| FILE-01 | User can upload a local file to the Code Interpreter environment | `writeFiles` tool via `invoke_code_interpreter`; `FileTransferManager.upload()` handles text/binary encoding; binary uses base64+decode pipeline |
| FILE-02 | User can download a file from the Code Interpreter environment to local machine | `readFiles` tool via `invoke_code_interpreter`; `FileTransferManager.download()` extracts content from response `content_text`; binary download uses base64-encode-on-CI+decode-locally pipeline |
| FILE-03 | File transfers show progress indication | `click.progressbar(length=file_size, label="Uploading filename")` with manual `bar.update()` for single files; iteration-based for glob batches |
| FILE-04 | File size limits are validated before upload (with clear error message) | Client-side check: text files <= 100 MB, binary files <= 74 MB (accounting for base64 overhead). Clear error: "File is X MB; limit is Y MB (Z MB for binary due to base64 encoding)" |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| click | >=8.0.0 | CLI subcommands + `click.progressbar` | Already in project; built-in progress bar sufficient for file transfers |
| pathlib | stdlib | Path manipulation, glob expansion, file I/O | Python standard library; already used throughout codebase |
| base64 | stdlib | Binary file encoding/decoding for writeFiles text-only API | Python standard library; standard approach for binary-over-text transport |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| os.path | stdlib | File size checking (`os.path.getsize`) | Pre-upload size validation |
| shlex | stdlib | Argument parsing for REPL upload/download commands | Splitting `upload "my file.py" remote-path` correctly |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| click.progressbar | Rich progress | Rich adds new dependency (~4 MB); click.progressbar is already available, sufficient for file transfers |
| click.progressbar | tqdm | tqdm adds new dependency; overkill for simple file upload progress |
| pathlib.Path.glob() | glob.glob() | pathlib is more Pythonic, already used in codebase |
| try/except UnicodeDecodeError | mimetypes.guess_type | mimetypes is unreliable: returns `None` for `.pkl`, `application/json` for `.json`; try/except is definitive |

**Installation:** No new dependencies needed. All required libraries are either stdlib or already in `pyproject.toml`.

## Architecture Patterns

### Recommended Module Structure
```
src/ci_shell/
  agentcore.py          # Add write_files(), read_files() methods
  file_transfer.py      # NEW: FileTransferManager orchestration
  cli.py                # Add upload/download CLI subcommands
  repl.py               # Add upload/download REPL command routing
```

### Pattern 1: Extending AgentCoreClient for File Tools
**What:** Add `write_files()` and `read_files()` to AgentCoreClient, following the same `_invoke` + `_parse_stream` pattern used by `execute_command`.
**When to use:** All file API calls.
**Example:**
```python
# Source: existing agentcore.py _invoke pattern
def write_files(self, session_id: str, files: list[dict]) -> CommandResult:
    """Write files to CI environment via writeFiles tool.

    Args:
        session_id: Active session ID.
        files: List of {"path": "remote-path", "text": "content"} dicts.

    Returns:
        CommandResult with content_text confirmation or error.
    """
    return self._invoke(session_id, "writeFiles", {"content": files})

def read_files(self, session_id: str, paths: list[str]) -> CommandResult:
    """Read files from CI environment via readFiles tool.

    Args:
        session_id: Active session ID.
        paths: List of remote file paths.

    Returns:
        CommandResult with content_text containing file content.
    """
    return self._invoke(session_id, "readFiles", {"paths": paths})
```

### Pattern 2: FileTransferManager Orchestration Layer
**What:** A class that coordinates local file I/O, validation, encoding, API calls, and progress display. Keeps file transfer logic separate from client (API layer) and CLI/REPL (UI layer).
**When to use:** All file transfer operations.
**Example:**
```python
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

@dataclass
class TransferResult:
    """Result of a single file transfer operation."""
    local_path: str
    remote_path: str
    success: bool
    size_bytes: int
    error: Optional[str] = None
    is_binary: bool = False

class FileTransferManager:
    """Orchestrates file transfers between local machine and CI environment.

    Handles:
    - Size validation (100 MB text, ~74 MB binary)
    - Binary detection (try read_text, fall back to base64)
    - Text upload via writeFiles
    - Binary upload via writeFiles + executeCommand (base64 decode)
    - Download via readFiles
    - Glob expansion for batch uploads
    - Progress indication via click.progressbar
    - Overwrite confirmation
    """

    # 100 MB API payload limit
    MAX_PAYLOAD_BYTES = 100 * 1024 * 1024
    # Base64 overhead factor: 4/3
    BASE64_OVERHEAD = 4 / 3
    # Effective binary limit: 100 MB / 1.333 = ~74.6 MB
    MAX_BINARY_BYTES = int(MAX_PAYLOAD_BYTES / BASE64_OVERHEAD)

    def __init__(self, client: AgentCoreClient, session_id: str):
        self._client = client
        self._session_id = session_id

    def upload(self, local_path: Path, remote_path: Optional[str] = None,
               force: bool = False) -> TransferResult:
        """Upload a single file."""
        ...

    def upload_glob(self, pattern: str, remote_dir: Optional[str] = None,
                    force: bool = False) -> list[TransferResult]:
        """Expand glob and upload matching files."""
        ...

    def download(self, remote_path: str, local_path: Optional[Path] = None,
                 force: bool = False) -> TransferResult:
        """Download a single file."""
        ...
```

### Pattern 3: Binary File Upload via Base64 + Decode Pipeline
**What:** For binary files, base64-encode content locally, send as text via `writeFiles` to a temp path, then decode on CI side via `executeCommand`.
**When to use:** Non-text files (images, compiled binaries, archives).
**Why:** The `writeFiles` API accepts only a `text` field -- no binary/bytes field. Sending raw binary bytes as text will corrupt the data.
**Example:**
```python
import base64

def _upload_binary(self, local_path: Path, remote_path: str) -> TransferResult:
    """Upload a binary file using base64 encode + decode pipeline."""
    raw = local_path.read_bytes()
    encoded = base64.b64encode(raw).decode("ascii")

    # Unique temp path to avoid collisions
    temp_path = f"/tmp/.ci_b64_{local_path.name}"

    # Step 1: Write base64-encoded content to temp file
    result = self._client.write_files(self._session_id, [
        {"path": temp_path, "text": encoded}
    ])
    if result.is_error:
        return TransferResult(
            local_path=str(local_path), remote_path=remote_path,
            success=False, size_bytes=len(raw),
            error=f"writeFiles failed: {result.content_text or result.stderr}",
            is_binary=True,
        )

    # Step 2: Decode on CI side and clean up temp file
    decode_cmd = f"base64 -d {temp_path} > {remote_path} && rm -f {temp_path}"
    decode_result = self._client.execute_command(self._session_id, decode_cmd)
    if decode_result.is_error or (decode_result.exit_code and decode_result.exit_code != 0):
        return TransferResult(
            local_path=str(local_path), remote_path=remote_path,
            success=False, size_bytes=len(raw),
            error=f"Decode failed: {decode_result.stderr or decode_result.stdout}",
            is_binary=True,
        )

    return TransferResult(
        local_path=str(local_path), remote_path=remote_path,
        success=True, size_bytes=len(raw), is_binary=True,
    )
```

### Pattern 4: Binary File Download via Base64 + Decode Pipeline
**What:** For binary file downloads, base64-encode on CI side via `executeCommand`, read the encoded content via `readFiles`, decode locally.
**When to use:** When the user knows the remote file is binary, or when direct `readFiles` returns corrupted content.
**Example:**
```python
def _download_binary(self, remote_path: str, local_path: Path) -> TransferResult:
    """Download a binary file using base64 encode on CI + decode locally."""
    temp_path = f"/tmp/.ci_b64_dl_{Path(remote_path).name}"

    # Step 1: Base64-encode on CI side
    encode_cmd = f"base64 {remote_path} > {temp_path}"
    encode_result = self._client.execute_command(self._session_id, encode_cmd)
    if encode_result.is_error:
        return TransferResult(...)

    # Step 2: Read the base64-encoded content
    read_result = self._client.read_files(self._session_id, [temp_path])
    encoded_text = read_result.content_text

    # Step 3: Decode locally and write
    raw = base64.b64decode(encoded_text)
    local_path.write_bytes(raw)

    # Step 4: Clean up temp file on CI
    self._client.execute_command(self._session_id, f"rm -f {temp_path}")

    return TransferResult(
        local_path=str(local_path), remote_path=remote_path,
        success=True, size_bytes=len(raw), is_binary=True,
    )
```

### Pattern 5: REPL Command Routing for Upload/Download
**What:** Extend `InteractiveShell._handle_input` to recognize `upload` and `download` as special REPL commands.
**When to use:** REPL mode file operations.
**Example:**
```python
# In repl.py _handle_input, before the default shell command path:
import shlex

if stripped.startswith("upload "):
    self._handle_upload(stripped[7:])
    return

if stripped.startswith("download "):
    self._handle_download(stripped[9:])
    return

def _handle_upload(self, args_str: str) -> None:
    """Handle upload command in REPL."""
    try:
        args = shlex.split(args_str)
    except ValueError as e:
        click.echo(click.style(f"Error: {e}", fg="red"), err=True)
        return

    if not args:
        click.echo("Usage: upload <local-path> [remote-path]", err=True)
        return

    local_path = Path(args[0]).expanduser()
    remote_path = args[1] if len(args) > 1 else None

    # Handle glob patterns
    if any(c in str(local_path) for c in "*?["):
        results = self._transfer_mgr.upload_glob(args[0], remote_path)
        self._display_batch_results(results)
    else:
        result = self._transfer_mgr.upload(local_path, remote_path)
        self._display_transfer_result(result)
```

### Pattern 6: CLI Subcommand with Auto-Resume
**What:** CLI `upload` and `download` subcommands that auto-create/resume a session before transferring.
**When to use:** Non-interactive file transfers (`ci-shell upload ./file.py`).
**Example:**
```python
@main.command()
@click.argument("local_path", type=click.Path(exists=True))
@click.argument("remote_path", required=False, default=None)
@click.option("--force", is_flag=True, help="Overwrite without confirmation")
@click.pass_context
def upload(ctx, local_path, remote_path, force):
    """Upload a file to Code Interpreter environment."""
    cfg = ctx.obj["config"]
    # Validate ci_id (same pattern as exec/shell)
    ...
    agentcore = AgentCoreClient(region=cfg.region, profile=cfg.profile)
    mgr = _get_session_manager(ctx, agentcore_client=agentcore)
    session, created = mgr.get_or_create()

    transfer = FileTransferManager(agentcore, session.session_id)
    local = Path(local_path)

    # Handle glob
    if any(c in local_path for c in "*?["):
        results = transfer.upload_glob(local_path, remote_path, force=force)
        _display_batch_summary(results)
    else:
        result = transfer.upload(local, remote_path, force=force)
        _display_transfer_result(result)
```

### Anti-Patterns to Avoid
- **Loading entire large files into memory without size check:** Always validate size BEFORE reading into memory. A 200 MB file would waste memory and fail at the API anyway.
- **Using Rich for progress bars:** Adds unnecessary dependency; `click.progressbar` is already available and sufficient.
- **Sending binary content directly in writeFiles text field:** Will corrupt binary data. Must base64-encode and use the two-step pipeline.
- **Silently overwriting existing files on download:** Always check and prompt (or require `--force`) per user decision.
- **Swallowing partial failures in glob uploads:** Must report per-file success/failure with summary.
- **Using `mimetypes.guess_type` for binary detection:** Unreliable -- returns `None` for `.pkl` files and `application/json` for `.json`. Use `try: path.read_text() except UnicodeDecodeError` instead; it is definitive.
- **Blocking on overwrite prompt in non-interactive CLI mode:** Add `--force` flag; detect TTY to auto-skip confirmation in piped/scripted contexts.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Glob expansion | Custom wildcard parser | `pathlib.Path.cwd().glob(pattern)` | Edge cases with nested globs, dotfiles, platform differences |
| Progress bars | Custom terminal animation | `click.progressbar(length=..., label=...)` | Already a dependency; handles terminal width, ETA, percent |
| Binary detection | Custom byte scanning or mimetypes | `try: path.read_text() except UnicodeDecodeError` | Python's codec is definitive; mimetypes is unreliable for many extensions |
| Base64 encoding | Custom encoding | `base64.b64encode(bytes).decode('ascii')` | Standard, well-tested, handles padding correctly |
| File size formatting | Custom division logic | `f"{size / 1024 / 1024:.1f} MB"` | Keep it simple; no library needed |
| Argument parsing for REPL commands | Manual string splitting | `shlex.split(args_str)` | Handles quoted strings with spaces: `upload "my file.py" target` |

**Key insight:** The `writeFiles` API accepts text content only (`{content: [{path: "...", text: "..."}]}`). Binary files MUST use the two-step pipeline: base64-encode locally, write to temp file via `writeFiles`, decode via `executeCommand`. This should be transparent to the user.

## Common Pitfalls

### Pitfall 1: Base64 Overhead Exceeding Payload Limit
**What goes wrong:** A 75 MB binary file becomes ~100 MB after base64 encoding, hitting or exceeding the 100 MB API payload limit.
**Why it happens:** Base64 encoding adds exactly 33.3% overhead (verified: 1,000,000 bytes -> 1,333,336 bytes).
**How to avoid:** Calculate effective binary limit as `100 MB / 1.3334 = 74.6 MB`. Validate binary file size against this lower limit BEFORE reading and encoding. Text files use the full 100 MB limit.
**Warning signs:** API returning payload-too-large errors on binary files well under 100 MB.

### Pitfall 2: readFiles Response Format Uncertainty
**What goes wrong:** Downloaded file content may appear in `content_text` (from `content` items), or in `structuredContent`, or in a different format entirely.
**Why it happens:** The `readFiles` tool response format is not fully documented; it may differ from `executeCommand`.
**How to avoid:** Parse both `content_text` and `structuredContent.stdout` in the response. Log the raw response shape on first use for debugging. The existing `_parse_stream` method already handles both locations.
**Warning signs:** Empty or missing file content on download; content appearing in unexpected fields.

### Pitfall 3: Glob Pattern Expanding to Too Many Files
**What goes wrong:** `upload *` in a large directory attempts to upload hundreds of files. With the 3 invocations/second rate limit and binary files requiring 2 invocations each, this could take minutes and hit throttling.
**Why it happens:** Unrestricted glob expansion combined with rate limits.
**How to avoid:** Show the count before proceeding: "Found 47 files. Upload all? [y/N]". Consider a cap (e.g., max 50 files per glob). For binary-heavy batches, account for 2 invocations per file.
**Warning signs:** Long-running batch uploads, ThrottlingException errors.

### Pitfall 4: Overwrite Prompt in Non-Interactive CLI Mode
**What goes wrong:** `ci-shell download results.csv` blocks waiting for overwrite confirmation when there is no TTY (e.g., in a CI pipeline or piped command).
**Why it happens:** Overwrite check uses `click.confirm()` which blocks on stdin.
**How to avoid:** Add `--force` flag for CLI subcommands. In REPL mode, always prompt. In CLI mode, detect TTY with `sys.stdin.isatty()` -- if no TTY, refuse to overwrite without `--force` (fail safe).
**Warning signs:** CI pipeline hangs on file transfer command.

### Pitfall 5: File Path Resolution on CI Side
**What goes wrong:** `upload data.csv` sends `{path: "data.csv"}` but the file does not appear where expected in the CI environment.
**Why it happens:** The CI sandbox working directory may not be the expected `/home/user` or `/workspace`.
**How to avoid:** Use relative paths by default (they resolve relative to CI CWD). Document that users can check CI CWD with `pwd` in the REPL. For absolute paths, pass them through unchanged.
**Warning signs:** File uploaded successfully (no error) but `ls` doesn't show it; file is in a different directory.

### Pitfall 6: Binary Download Corruption
**What goes wrong:** Binary files downloaded via `readFiles` are corrupted because the content was returned as text with encoding issues.
**Why it happens:** `readFiles` likely returns content as text; binary bytes get mangled through text encoding/decoding.
**How to avoid:** For binary downloads, use the reverse pipeline: `base64 <file> > /tmp/encoded` on CI, then `readFiles` the encoded file, then `base64.b64decode` locally. Provide a `--binary` flag or auto-detect based on file extension/content probe.
**Warning signs:** Downloaded files differ in size from originals; images won't open; archives are corrupt.

### Pitfall 7: Race Condition with Temp File Names
**What goes wrong:** Two concurrent binary uploads using the same temp path `/tmp/.ci_b64_data.csv` overwrite each other.
**Why it happens:** Static temp path construction based only on filename.
**How to avoid:** Include a unique suffix in temp paths: `f"/tmp/.ci_b64_{uuid.uuid4().hex[:8]}_{filename}"`. Or use Python's `secrets.token_hex(4)` for shorter random suffix.
**Warning signs:** Intermittent upload corruption when uploading files with the same name from different directories.

## Code Examples

### Upload a Text File (Simple Case)
```python
# Source: existing agentcore.py pattern + CONTEXT.md tool schema
from pathlib import Path

# Read local file as text
content = Path("data.csv").read_text(encoding="utf-8")

# Send to CI via writeFiles
result = client.write_files(session_id, [
    {"path": "data.csv", "text": content}
])
# result.content_text contains confirmation message
# result.is_error indicates success/failure
```

### Upload a Binary File (Base64 Pipeline)
```python
import base64
import secrets
from pathlib import Path

local_path = Path("image.png")
remote_path = "image.png"
raw = local_path.read_bytes()
encoded = base64.b64encode(raw).decode("ascii")

# Unique temp path
temp_path = f"/tmp/.ci_b64_{secrets.token_hex(4)}_{local_path.name}"

# Step 1: Write base64 content to temp file on CI
client.write_files(session_id, [{"path": temp_path, "text": encoded}])

# Step 2: Decode on CI and clean up
client.execute_command(session_id,
    f"base64 -d {temp_path} > {remote_path} && rm -f {temp_path}")
```

### Download a Text File
```python
# Read file content from CI
result = client.read_files(session_id, ["results.csv"])
content = result.content_text

# Write locally
Path("results.csv").write_text(content, encoding="utf-8")
```

### Download a Binary File (Base64 Pipeline)
```python
import base64

remote_path = "output.png"
temp_path = f"/tmp/.ci_b64_dl_{secrets.token_hex(4)}_{Path(remote_path).name}"

# Step 1: Base64-encode on CI
client.execute_command(session_id, f"base64 {remote_path} > {temp_path}")

# Step 2: Read encoded content
result = client.read_files(session_id, [temp_path])

# Step 3: Decode locally
raw = base64.b64decode(result.content_text)
Path("output.png").write_bytes(raw)

# Step 4: Clean up temp on CI
client.execute_command(session_id, f"rm -f {temp_path}")
```

### Click Progress Bar for Single File Upload
```python
import click

file_size = local_path.stat().st_size
with click.progressbar(
    length=file_size,
    label=f"Uploading {local_path.name}",
    show_eta=True,
    show_percent=True,
) as bar:
    # For single-file upload, update to 100% after API call completes
    # (no chunked streaming available in writeFiles API)
    content = local_path.read_text()
    bar.update(file_size // 2)  # Show reading progress
    client.write_files(session_id, [{"path": remote_name, "text": content}])
    bar.update(file_size - file_size // 2)  # Show upload complete
```

### Click Progress Bar for Batch Upload
```python
import click
from pathlib import Path

files = sorted(Path.cwd().glob("*.py"))
results = []
with click.progressbar(files, label="Uploading") as bar:
    for f in bar:
        result = transfer_mgr.upload(f)
        results.append(result)

# Display summary
success = [r for r in results if r.success]
failed = [r for r in results if not r.success]
click.echo(f"{len(success)}/{len(results)} uploaded successfully.")
if failed:
    for r in failed:
        click.echo(click.style(f"  Failed: {r.local_path} - {r.error}", fg="red"), err=True)
```

### Binary Detection via Try/Except
```python
def _detect_and_read(self, path: Path) -> tuple[str, bool]:
    """Read file content and detect if binary.

    Returns:
        Tuple of (content_string, is_binary).
        For text: content is the raw text.
        For binary: content is base64-encoded string.
    """
    try:
        content = path.read_text(encoding="utf-8")
        return content, False
    except UnicodeDecodeError:
        raw = path.read_bytes()
        encoded = base64.b64encode(raw).decode("ascii")
        return encoded, True
```

### Size Validation Before Upload
```python
def _validate_size(self, path: Path, is_binary: bool) -> None:
    """Validate file size against API limits.

    Raises:
        ValueError: If file exceeds size limit.
    """
    size = path.stat().st_size
    if is_binary:
        limit = self.MAX_BINARY_BYTES  # ~74.6 MB
        limit_label = f"{limit / 1024 / 1024:.0f} MB (binary, due to base64 encoding)"
    else:
        limit = self.MAX_PAYLOAD_BYTES  # 100 MB
        limit_label = f"{limit / 1024 / 1024:.0f} MB"

    if size > limit:
        size_mb = size / 1024 / 1024
        raise ValueError(
            f"File is {size_mb:.1f} MB; limit is {limit_label}."
        )
```

### REPL Upload/Download with shlex Parsing
```python
import shlex

def _handle_upload(self, args_str: str) -> None:
    """Parse and execute upload command in REPL."""
    try:
        args = shlex.split(args_str)
    except ValueError as e:
        click.echo(click.style(f"Invalid syntax: {e}", fg="red"), err=True)
        return

    if not args:
        click.echo("Usage: upload <local-path> [remote-path]", err=True)
        return

    local_str = args[0]
    remote_path = args[1] if len(args) > 1 else None

    # Handle glob patterns
    if any(c in local_str for c in "*?["):
        matches = sorted(Path.cwd().glob(local_str))
        if not matches:
            click.echo(f"No files match pattern: {local_str}", err=True)
            return
        click.echo(f"Found {len(matches)} file(s) matching '{local_str}'.")
        results = self._transfer_mgr.upload_glob(local_str, remote_path)
        self._display_batch_results(results)
    else:
        local_path = Path(local_str).expanduser().resolve()
        if not local_path.exists():
            click.echo(click.style(f"File not found: {local_str}", fg="red"), err=True)
            return
        if not local_path.is_file():
            click.echo(click.style(f"Not a file: {local_str}", fg="red"), err=True)
            return
        result = self._transfer_mgr.upload(local_path, remote_path)
        self._display_transfer_result(result)
```

### CLI Subcommand with Session Auto-Resume
```python
@main.command()
@click.argument("local_path")
@click.argument("remote_path", required=False, default=None)
@click.option("--force", is_flag=True, help="Overwrite without confirmation")
@click.pass_context
def upload(ctx, local_path, remote_path, force):
    """Upload a file to Code Interpreter environment.

    LOCAL_PATH can be a file path or a glob pattern (e.g., *.py).
    REMOTE_PATH defaults to the same filename in CI working directory.
    """
    cfg = ctx.obj["config"]
    if not cfg.ci_id:
        # Show actionable error (same as exec/shell)
        ...
        sys.exit(1)

    agentcore = AgentCoreClient(region=cfg.region, profile=cfg.profile)
    mgr = _get_session_manager(ctx, agentcore_client=agentcore)
    session, created = mgr.get_or_create()

    transfer = FileTransferManager(agentcore, session.session_id)

    # Handle glob vs single file
    if any(c in local_path for c in "*?["):
        results = transfer.upload_glob(local_path, remote_path, force=force)
        # Display batch summary
    else:
        local = Path(local_path).expanduser().resolve()
        result = transfer.upload(local, remote_path, force=force)
        # Display single result
```

## Discretionary Recommendations

### Progress Bar: Use click.progressbar
**Recommendation:** Use `click.progressbar` exclusively. No Rich dependency.

For single file uploads, the progress bar is somewhat approximate since `writeFiles` is a single API call (no chunked upload). Strategy:
- Show progress in two phases: "reading" (local file read) and "uploading" (API call).
- For small files (< 1 MB), skip the progress bar entirely -- it flashes too fast to be useful.
- For batch uploads (glob), use the iterable form: `with click.progressbar(files, label="Uploading") as bar:`.

### Client-Side Size Limit: 74 MB Binary / 100 MB Text
**Recommendation:** Set limits based on verified base64 math.

- **Text files:** 100 MB (the API payload limit directly).
- **Binary files:** 74 MB (`100 MB / 1.3334 = 74.63 MB`, rounded down conservatively).
- Validate BEFORE reading the file into memory (use `os.path.getsize()`).
- Error message includes the reason: "File is 80.5 MB; limit is 74 MB for binary files (base64 encoding adds 33% overhead)."

### Binary File Handling: Base64 Encode + Decode Script
**Recommendation:** Use the two-step base64 pipeline transparently.

Approach:
1. Try `path.read_text(encoding='utf-8')` -- if it succeeds, file is text.
2. If `UnicodeDecodeError`, read as bytes, base64-encode, upload to temp path, decode via `executeCommand`.
3. For downloads, try text first. If the content looks corrupt or the user specifies `--binary`, use the reverse base64 pipeline.

This is transparent to the user -- they just run `upload image.png` and it works.

### readFiles Response Extraction
**Recommendation:** Use `content_text` from the existing `_parse_stream` output.

The existing `_parse_stream` already accumulates text from `result.content[].text` items into `content_text`. This is likely where `readFiles` returns file content. If `content_text` is empty, check `stdout` as a fallback (in case `readFiles` uses `structuredContent.stdout`).

### Batching: Individual writeFiles Calls per File
**Recommendation:** Send one `writeFiles` call per file, not batched.

Reasons:
1. The `writeFiles` API accepts a `content` array, so batching IS possible for text files.
2. However, binary files require a follow-up `executeCommand` for decoding, making batching complex.
3. Individual calls enable per-file progress reporting and error handling (partial failure per user decision).
4. The 3 invocations/second rate limit means batching small text files into groups of ~3-5 could improve throughput. But for clarity and simplicity in v1, send individually. Optimize in v2 if batch upload speed becomes a user concern.

Exception: For small text-only batches (all files pass `read_text` without error, each < 1 MB), consider batching into a single `writeFiles` call with multiple content items to reduce latency.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| 10 MB assumed payload limit | 100 MB confirmed payload limit | CONTEXT.md (Phase 4 discussion) | Much larger files supported; binary limit ~74 MB |
| push/pull command naming | upload/download command naming | CONTEXT.md user decision | Consistent naming in REPL and CLI |
| Separate CLI push/pull commands | Unified upload/download in both REPL and CLI | CONTEXT.md user decision | Single code path, less duplication |
| invoke_inline_agent with LLM | invoke_code_interpreter direct | Phase 3 refactor | No LLM in file transfer path; lower latency, predictable |

**Deprecated/outdated:**
- `push`/`pull` naming: replaced by `upload`/`download` per user decision.
- 10 MB file limit: corrected to 100 MB per user-confirmed API documentation.
- Separate CLI commands for file transfers: unified approach works in both contexts.

## Open Questions

1. **readFiles response format for binary files**
   - What we know: `writeFiles` accepts `{text: "..."}` field, suggesting text-only. The `_parse_stream` method extracts `content_text` from `content[].text` items.
   - What's unclear: Does `readFiles` return base64-encoded content for binary files, or does it attempt to return raw text (corrupting binary data)?
   - Recommendation: Test with a known binary file during implementation. If `readFiles` returns corrupted binary, implement the reverse base64 pipeline (encode on CI, decode locally). This is LOW risk because the fallback pipeline is well-understood.

2. **writeFiles path resolution**
   - What we know: Relative paths likely resolve to CI working directory. Absolute paths like `/tmp/file` should work.
   - What's unclear: The exact CI sandbox working directory. Users can check with `pwd` in the REPL.
   - Recommendation: Use relative paths by default (matching the user decision "same filename in CI CWD"). Document in help text that paths are relative to CI working directory.

3. **readFiles content extraction from response**
   - What we know: `_parse_stream` extracts from both `structuredContent` and `content` items. `content_text` accumulates text content items.
   - What's unclear: Whether `readFiles` returns content in `structuredContent.stdout`, `content[].text`, or some other field.
   - Recommendation: Parse both locations (already handled by `_parse_stream`). Add debug logging on first `readFiles` call to capture raw response shape. If neither location has content, fall back to concatenating all text from the response.

4. **Large file memory usage**
   - What we know: Files up to 100 MB must be read into memory for the API call (no streaming upload API).
   - What's unclear: Whether the CI environment has memory constraints that affect file transfer.
   - Recommendation: For files > 50 MB, consider reading in chunks and base64-encoding incrementally. But since the API requires the full payload in a single call, the entire content must be in memory eventually. Accept this limitation for v1; recommend S3 for files > 100 MB (out of scope for Phase 4).

## Sources

### Primary (HIGH confidence)
- Existing codebase: `agentcore.py` `_invoke` method, `_parse_stream` response parsing, `CommandResult` dataclass -- verified by reading implementation
- Existing codebase: `cli.py` subcommand patterns with Click (`exec_command`, `shell_command`) -- verified by reading implementation
- Existing codebase: `repl.py` `InteractiveShell._handle_input` routing -- verified by reading implementation
- CONTEXT.md: User decisions from discuss-phase (API tool signatures, 100 MB limit, upload/download naming, glob support)
- click documentation: `click.progressbar` API with `length`, `label`, `show_eta`, `show_percent`, `update()` method -- verified via web fetch
- Python stdlib: `base64.b64encode` verified to produce exactly 33.3% overhead (tested: 1MB -> 1.333 MB)
- Python stdlib: `try: read_text() except UnicodeDecodeError` confirmed more reliable than `mimetypes.guess_type` (tested: `.pkl` returns None, `.json` returns `application/json` not `text/*`)

### Secondary (MEDIUM confidence)
- ROADMAP.md: Phase 4 deliverables and success criteria
- STATE.md: Prior decisions from Phase 1-3 execution, 160 passing tests as baseline

### Tertiary (LOW confidence)
- `readFiles`/`writeFiles` exact response format -- inferred from existing `_parse_stream` pattern but not tested with real API
- Binary file handling through base64 pipeline -- architecture is sound but needs runtime validation
- Glob expansion behavior with large directories -- may need cap or confirmation prompt

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH -- all stdlib/existing deps, well-understood patterns, no new dependencies
- Architecture: HIGH -- extends existing AgentCoreClient pattern, clear module structure, follows established cli.py/repl.py integration patterns
- Pitfalls: MEDIUM -- binary handling and readFiles response format need runtime validation; base64 overhead math verified

**Research date:** 2026-02-20
**Valid until:** 2026-03-20 (stable domain; API tools and patterns unlikely to change)
