# Architecture & Design Decisions

**Project:** Code Interpreter Shell (ci-shell)
**Researched:** 2026-02-19
**Overall confidence:** HIGH

## Executive Summary

This document analyzes key architecture decisions for ci-shell, a CLI tool providing an interactive shell on top of AWS AgentCore Code Interpreter. Research focused on seven critical areas: language choice, distribution strategy, configuration management, session state storage, error recovery, security considerations, and testing strategy.

**Core Recommendations:**
- **Language:** Python with boto3 (HIGH confidence)
- **Distribution:** pip package + Homebrew formula (MEDIUM confidence)
- **Configuration:** XDG Base Directory (~/.config/ci-shell/) with dotfile fallback (HIGH confidence)
- **Session State:** JSON file storage, SQLite if complex queries needed (HIGH confidence)
- **Architecture:** Click for CLI framework, prompt_toolkit for rich terminal UX (HIGH confidence)

## 1. Language Choice: Python vs Node.js vs Bash

### Recommendation: Python

**Rationale:** Python provides the best balance of AWS SDK maturity, terminal handling libraries, and distribution ease for this use case.

### Comparison Matrix

| Criterion | Python | Node.js | Bash | Winner |
|-----------|--------|---------|------|--------|
| AWS SDK Support | boto3 - comprehensive, 300+ services, well-documented | AWS SDK v3 - comprehensive, 300+ services, modular | AWS CLI wrapper only | Python/Node.js (tie) |
| Terminal I/O | readline (stdlib), prompt_toolkit (rich), cmd (stdlib) | REPL module (stdlib), inquirer, blessed | Limited, manual handling | Python |
| Distribution | pip, PyPI, PyInstaller for binaries | npm, standalone binaries with pkg | Shell script (universal but fragile) | Python |
| Developer Familiarity | High (AWS tooling standard) | Medium-High | Medium | Python |
| Type Safety | Optional (type hints + mypy) | TypeScript support (AWS SDK built in TS) | None | Node.js |
| Build Complexity | Low (pure Python) or Medium (PyInstaller) | Medium (bundling required) | None | Bash |

### AWS SDK Analysis

**Python (boto3):**
- **Confidence:** HIGH
- **Source:** Official AWS documentation (aws.amazon.com)
- Comprehensive coverage of all AWS services
- Automatic pagination, waiters, resource abstractions
- Mature credential chain integration
- Standard in AWS ecosystem (AWS CLI v2 uses Python)
- Thread-safe when sessions created per-thread

**Node.js (AWS SDK v3):**
- **Confidence:** HIGH
- **Source:** Official AWS documentation (aws.amazon.com)
- Full TypeScript support with first-class types
- Modular architecture (tree-shakeable imports)
- Middleware stack for customization
- Suitable for server-side applications
- Credential chain compatible

**Bash (AWS CLI wrapper):**
- **Confidence:** MEDIUM
- Limited to subprocess calls to `aws` CLI
- No programmatic credential management
- JSON parsing required (jq dependency)
- Difficult error handling and state management

### Terminal I/O Capabilities

**Python:**
- **Confidence:** HIGH
- **Source:** Official Python documentation (docs.python.org)
- **readline:** Built-in history, line editing, completion
- **cmd:** Framework for line-oriented command interpreters
- **prompt_toolkit:** Advanced features (syntax highlighting, multi-line editing, auto-suggestions)
- **click + click-repl:** Production-grade CLI framework with REPL support

**Node.js:**
- **Confidence:** HIGH
- **Source:** Official Node.js documentation (nodejs.org)
- **REPL module:** Built-in, feature-rich interactive shell
- Reverse-i-search, tab completion, editor mode
- Context persistence between commands
- Multi-line input support

**Bash:**
- **Confidence:** LOW (limited capabilities)
- Manual prompt handling with `read`
- No built-in command parsing
- Limited history management

### Distribution Analysis

**Python (pip + PyInstaller):**
- **Confidence:** HIGH
- **Source:** PyInstaller documentation (pyinstaller.org), Homebrew formula for awscli
- **pip:** Standard package manager, works on all platforms
- **PyInstaller:** Bundle to standalone executable (no Python required)
- **Limitation:** Must build per platform (not a cross-compiler)
- **Example:** AWS CLI v2 distributed as platform-specific installers built from Python

**Node.js (npm + pkg):**
- **Confidence:** MEDIUM
- **npm:** Standard package manager
- Standalone binaries possible with pkg or nexe
- Larger binary size than compiled languages

**Bash:**
- **Confidence:** HIGH (for simple cases)
- Universal on Unix systems
- No installation required
- Fragile for complex logic

### Decision: Python

**Why:**
1. AWS CLI v2 itself is Python-based, proving Python's suitability for AWS API wrappers
2. boto3 is the most mature AWS SDK with excellent documentation
3. Python's terminal libraries (prompt_toolkit, click-repl) provide rich interactive experiences
4. Distribution via pip is standard for dev tools, with PyInstaller fallback for non-Python users
5. Strong ecosystem for testing (pytest, moto for AWS mocking)

**Trade-offs:**
- Slightly slower startup than compiled binaries (Go/Rust)
- Requires Python installation if not using PyInstaller
- Node.js would provide better TypeScript integration (not critical for this project)

## 2. Distribution Strategy

### Recommendation: pip package (primary) + Homebrew formula (secondary)

**Rationale:** Most developers already have Python and pip. Homebrew provides easier installation for macOS/Linux users who prefer managed packages.

### Distribution Options Analyzed

| Method | Pros | Cons | Use Case |
|--------|------|------|----------|
| **pip (PyPI)** | Standard Python distribution, versioned, dependency management | Requires Python/pip | Developers with Python |
| **Homebrew** | No Python knowledge needed, auto-updates | macOS/Linux only, delayed updates | Mac/Linux users |
| **PyInstaller binary** | No Python required, single executable | Large file size (40-60 MB), per-platform build | Non-Python users |
| **Shell script** | Universal, no dependencies | Limited functionality, fragile | Not suitable for this project |

### Distribution Examples from Research

**AWS CLI v2:**
- **Confidence:** HIGH
- **Source:** GitHub aws/aws-cli, Homebrew formula
- Primary: Platform-specific installers (macOS .pkg, Windows .msi, Linux executable)
- Secondary: pip (for development/contributors)
- Built from Python but distributed as standalone binaries

**GitHub CLI (gh):**
- **Confidence:** HIGH
- **Source:** Local system inspection, GitHub cli/cli
- Written in Go, distributed as compiled binary
- Available via Homebrew, apt, yum, Chocolatey, GitHub releases
- Single executable, no runtime required

**kubectl:**
- **Confidence:** HIGH
- **Source:** Local system inspection, kubernetes/kubectl
- Written in Go, distributed as compiled binary
- Available via Homebrew, apt, yum, direct download
- Configuration in ~/.kube/ (not XDG compliant)

### Recommended Approach

**Phase 1: pip package**
```bash
pip install ci-shell
```
- Quick to set up
- Leverages existing Python packaging infrastructure
- Supports virtual environments

**Phase 2: Homebrew formula**
```bash
brew install ci-shell
```
- Tap formula referencing PyPI package
- Automatic dependency resolution (Python, boto3)

**Phase 3 (optional): Standalone binary**
```bash
# PyInstaller build
pyinstaller ci-shell.spec
```
- For users without Python
- Larger distribution (includes Python runtime)
- Platform-specific builds required

**Not recommended:** Docker image (unnecessary overhead for a CLI tool that needs local filesystem access)

## 3. Configuration Management

### Recommendation: XDG Base Directory (~/.config/ci-shell/) with dotfile fallback

**Rationale:** Follow modern Unix conventions. AWS CLI uses ~/.aws/, gh CLI uses ~/.config/gh/, establishing precedent for both patterns.

### XDG Base Directory Specification

- **Confidence:** MEDIUM (couldn't access full spec, but widely adopted pattern)
- **Source:** Attempted freedesktop.org (redirect failed), observed from gh CLI
- **Standard locations:**
  - Config: `~/.config/` (or `$XDG_CONFIG_HOME/`)
  - Data: `~/.local/share/` (or `$XDG_DATA_HOME/`)
  - Cache: `~/.cache/` (or `$XDG_CACHE_HOME/`)

### Configuration Pattern Comparison

| Tool | Location | Format | Notes |
|------|----------|--------|-------|
| **AWS CLI** | `~/.aws/config`, `~/.aws/credentials` | INI-style | Non-XDG, established before XDG adoption |
| **GitHub CLI** | `~/.config/gh/config.yml`, `~/.config/gh/hosts.yml` | YAML | XDG-compliant |
| **kubectl** | `~/.kube/config` | YAML | Non-XDG |
| **Docker** | `~/.docker/config.json` | JSON | Non-XDG |

### Recommended Configuration Structure

```
~/.config/ci-shell/
├── config.json          # Primary configuration
├── sessions.json        # Session state storage
└── history              # Command history file

# Fallback (for compatibility)
~/.ci-shell.json         # Single-file config if XDG not available
```

### Configuration Schema

**config.json:**
```json
{
  "default_profile": "dev",
  "profiles": {
    "dev": {
      "code_interpreter_id": "ci-abc123",
      "region": "us-west-2",
      "aws_profile": "default"
    },
    "prod": {
      "code_interpreter_id": "ci-xyz789",
      "region": "us-east-1",
      "aws_profile": "production"
    }
  },
  "preferences": {
    "auto_resume": true,
    "confirm_kill": true,
    "history_size": 1000
  }
}
```

### Configuration Precedence

Following AWS CLI pattern:
1. **Command-line flags** (highest priority)
2. **Environment variables** (`CI_SHELL_PROFILE`, `CI_SHELL_REGION`)
3. **Config file** (`~/.config/ci-shell/config.json`)
4. **Defaults** (lowest priority)

**Source:** AWS CLI documentation (docs.aws.amazon.com/cli/)
**Confidence:** HIGH

### Environment Variables

```bash
# Override default profile
export CI_SHELL_PROFILE=prod

# Override Code Interpreter ID
export CI_SHELL_CODE_INTERPRETER_ID=ci-abc123

# Override AWS profile
export AWS_PROFILE=production

# Override AWS region
export AWS_REGION=us-west-2

# Override config file location
export CI_SHELL_CONFIG_FILE=~/.my-ci-config.json
```

## 4. Session State Storage

### Recommendation: JSON file for simplicity, SQLite if queries needed

**Rationale:** Session state is simple key-value data. JSON provides human-readable storage suitable for debugging. SQLite adds query capabilities if needed for multiple concurrent sessions or history tracking.

### Session Data Requirements

**Minimum session metadata:**
```python
{
    "session_id": "sess-abc123...",
    "code_interpreter_id": "ci-xyz789",
    "created_at": "2026-02-19T18:30:00Z",
    "expires_at": "2026-02-20T02:30:00Z",  # 8 hours later
    "last_accessed": "2026-02-19T19:45:00Z",
    "status": "active",
    "profile": "dev",
    "region": "us-west-2"
}
```

### Storage Options Analysis

| Option | Pros | Cons | Best For |
|--------|------|------|----------|
| **JSON file** | Simple, human-readable, no dependencies | No query capabilities, manual locking needed | Single session, simple state |
| **SQLite** | ACID, queries, thread-safe, built-in | Slightly more complex, binary format | Multiple sessions, history tracking |
| **Pickle** | Python-native serialization | Not human-readable, Python-only, security risks | Not recommended |
| **In-memory only** | Fast | Lost on exit, no resume capability | Not suitable for this use case |

### Recommendation: JSON with Path to SQLite

**Phase 1: JSON file**
- **Confidence:** HIGH
- **Source:** Python sqlite3 documentation, tempfile documentation
- File: `~/.config/ci-shell/sessions.json`
- Simple structure: `{"current": {...}, "history": [...]}`
- Use `json.dump()` and `json.load()`
- File locking with `fcntl` (Unix) or `msvcrt` (Windows) if needed

**Phase 2 (if needed): Migrate to SQLite**
- **Confidence:** HIGH
- **Source:** Python sqlite3 documentation (docs.python.org)
- File: `~/.config/ci-shell/sessions.db`
- Tables: `sessions`, `command_history`
- ACID transactions ensure consistency
- Thread-safe with `check_same_thread=False`

**Why JSON first:**
1. Simpler to implement and debug
2. Human-readable for troubleshooting
3. No schema migrations needed initially
4. Can migrate to SQLite later without breaking changes

**When to use SQLite:**
- If supporting multiple concurrent sessions
- If implementing rich command history search
- If adding analytics/usage tracking
- If query performance becomes an issue

### Session Lifecycle Management

```python
# Pseudo-code for session management
class SessionManager:
    def __init__(self, config_dir):
        self.sessions_file = config_dir / "sessions.json"

    def get_current_session(self):
        """Load current session, validate expiry."""
        data = self._load_json()
        session = data.get("current")
        if session and self._is_expired(session):
            return None  # Session expired
        return session

    def save_session(self, session_data):
        """Save session to disk."""
        data = self._load_json()
        data["current"] = session_data
        data.setdefault("history", []).append(session_data)
        self._save_json(data)

    def clear_session(self):
        """Remove current session (on explicit kill)."""
        data = self._load_json()
        data["current"] = None
        self._save_json(data)

    def _is_expired(self, session):
        """Check if session is past 8-hour lifespan."""
        expires = datetime.fromisoformat(session["expires_at"])
        return datetime.now(timezone.utc) > expires
```

## 5. Error Recovery Patterns

### Recommendation: Graceful degradation with clear user guidance

**Rationale:** Network issues and session expiry are inevitable. Users need clear feedback and recovery paths.

### Common Failure Scenarios

| Scenario | Detection | User Experience | Recovery |
|----------|-----------|----------------|----------|
| **Session expired** | 401/403 on invoke call | "Session expired. Starting new session..." | Auto-create new session |
| **Network timeout** | ConnectionError exception | "Network timeout. Retrying... (1/3)" | Exponential backoff retry |
| **CI not found** | 404 on create session | "Code Interpreter 'ci-xyz' not found. Check config." | Exit with error code 1 |
| **Credential failure** | NoCredentialsError | "AWS credentials not found. Run 'aws configure'." | Exit with error code 2 |
| **API throttling** | 429 response | "Rate limited. Waiting 30s..." | Automatic retry with backoff |
| **Invalid command** | CI returns error | Show CI error message | Continue (don't exit) |

### Error Handling Architecture

**Source:** CLI Guidelines (clig.dev), AWS Lambda Powertools patterns
**Confidence:** MEDIUM (general patterns, not CI-specific)

**Principles:**
1. **Rewrite system errors into user-friendly messages**
   - Bad: `botocore.exceptions.NoCredentialsError: Unable to locate credentials`
   - Good: `AWS credentials not configured. Run 'aws configure' or set AWS_PROFILE.`

2. **Provide actionable next steps**
   - Bad: `Error: Session not found`
   - Good: `Session expired. Creating new session...`

3. **Use stderr for errors, stdout for output**
   - Enables piping: `ci-shell execute 'ls' | grep txt`

4. **Exit codes for automation**
   - 0: Success
   - 1: User error (config, input)
   - 2: System error (network, AWS)
   - 130: Interrupted (Ctrl+C)

### Retry Logic

```python
import boto3
from botocore.exceptions import ClientError
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    reraise=True
)
def invoke_code_interpreter(session_id, command):
    """Invoke CI with automatic retry on transient failures."""
    try:
        response = bedrock_client.invoke_code_interpreter(
            sessionId=session_id,
            code=command
        )
        return response
    except ClientError as e:
        error_code = e.response['Error']['Code']
        if error_code in ['ThrottlingException', 'ServiceUnavailable']:
            # Retryable error
            raise
        elif error_code == 'ResourceNotFoundException':
            # Non-retryable: session doesn't exist
            return None
        else:
            # Unknown error, don't retry
            raise
```

### Session Expiry Handling

**Approach:** Detect expiry, inform user, auto-create new session (with confirmation if preference set).

```python
def execute_command(self, command):
    """Execute command, handling session expiry."""
    session = self.session_manager.get_current_session()

    if session is None:
        if self.config.get('auto_resume'):
            click.echo("Session expired. Creating new session...", err=True)
            session = self._create_session()
        else:
            click.echo("Session expired. Run 'ci-shell resume' to start new session.", err=True)
            raise SystemExit(1)

    try:
        response = self._invoke(session['session_id'], command)
        return response
    except SessionExpiredError:
        # Session expired mid-request
        self.session_manager.clear_session()
        return self.execute_command(command)  # Retry once
```

## 6. Security Considerations

### Credential Handling

**Principle:** Never store AWS credentials directly. Use boto3's credential chain.

**Source:** boto3 documentation, AWS CLI documentation
**Confidence:** HIGH

**Credential Chain (in order):**
1. Environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`)
2. Shared credential file (`~/.aws/credentials`)
3. AWS config file (`~/.aws/config`)
4. IAM role (if running on EC2/ECS)
5. SSO credentials (`~/.aws/sso/`)

**Implementation:**
```python
import boto3

# Let boto3 handle credential resolution
session = boto3.Session(
    profile_name=config.get('aws_profile'),
    region_name=config.get('region')
)
bedrock_client = session.client('bedrock-agent-runtime')
```

**Never:**
- Store credentials in config files
- Log credential values
- Pass credentials as CLI arguments (visible in process list)

### Sensitive Data in Logs

**Source:** AWS Lambda Powertools (data masking utility)
**Confidence:** MEDIUM (general pattern)

**Approach:** Sanitize logs before writing.

```python
import logging
import re

class SanitizingFormatter(logging.Formatter):
    """Redact sensitive data from log messages."""

    PATTERNS = [
        (re.compile(r'AKIA[0-9A-Z]{16}'), '[AWS_ACCESS_KEY]'),  # AWS access keys
        (re.compile(r'sess-[a-f0-9]{32}'), '[SESSION_ID]'),     # Session IDs
        (re.compile(r'"Authorization":\s*"[^"]+"'), '"Authorization": "[REDACTED]"'),
    ]

    def format(self, record):
        message = super().format(record)
        for pattern, replacement in self.PATTERNS:
            message = pattern.sub(replacement, message)
        return message
```

**What to sanitize:**
- AWS access keys
- Session tokens
- Session IDs (potentially sensitive)
- Authorization headers
- File contents (user may pipe sensitive data)

### Temporary File Cleanup

**Source:** Python tempfile documentation
**Confidence:** HIGH

**Use tempfile module for automatic cleanup:**

```python
import tempfile
import atexit

class TempFileManager:
    """Manage temporary files with guaranteed cleanup."""

    def __init__(self):
        self.temp_files = []
        atexit.register(self.cleanup)

    def create_temp_file(self, prefix='ci-shell-'):
        """Create temporary file with automatic cleanup."""
        fd, path = tempfile.mkstemp(prefix=prefix, suffix='.tmp')
        os.close(fd)  # Close fd, keep path
        self.temp_files.append(path)
        return path

    def cleanup(self):
        """Remove all temporary files."""
        for path in self.temp_files:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass
```

**Security features:**
- Files created with restrictive permissions (0o600)
- No race conditions (uses `os.O_EXCL`)
- Automatic cleanup on exit
- Random filenames prevent guessing

### File Transfer Security

**Concerns:**
- Uploading sensitive files to AWS (user responsibility, but warn)
- Downloaded files may contain sensitive data
- File path traversal attacks

**Mitigations:**
```python
def safe_download_path(remote_path, local_dir):
    """Prevent path traversal attacks."""
    # Normalize and resolve paths
    local_dir = Path(local_dir).resolve()
    target_path = (local_dir / remote_path).resolve()

    # Ensure target is within local_dir
    if not target_path.is_relative_to(local_dir):
        raise ValueError(f"Invalid download path: {remote_path}")

    return target_path
```

### Configuration File Permissions

**Ensure config files are not world-readable:**

```python
def ensure_secure_permissions(path):
    """Set config file to user-only read/write."""
    path = Path(path)
    if path.exists():
        path.chmod(0o600)  # rw-------
```

## 7. Testing Strategy

### Recommendation: pytest + moto for AWS mocking + integration tests

**Rationale:** pytest is the standard Python testing framework. moto provides comprehensive AWS API mocking. Integration tests validate real AWS interactions.

### Testing Pyramid

| Level | Framework | Coverage | Purpose |
|-------|-----------|----------|---------|
| **Unit** | pytest | 70-80% | Business logic, parsing, formatting |
| **Integration (mocked)** | pytest + moto | 15-20% | AWS API interactions (mocked) |
| **Integration (real)** | pytest + real AWS | 5-10% | End-to-end validation |
| **Manual** | N/A | Ad-hoc | UX, terminal rendering |

### Unit Testing

**Source:** pytest documentation
**Confidence:** HIGH

**Test structure:**
```
tests/
├── unit/
│   ├── test_config.py          # Config parsing, validation
│   ├── test_session_manager.py # Session state management
│   ├── test_command_parser.py  # Command parsing logic
│   └── test_formatter.py       # Output formatting
├── integration/
│   ├── test_aws_mocked.py      # Mocked AWS API calls
│   └── test_aws_real.py        # Real AWS (CI=true only)
└── fixtures/
    ├── config_samples.json
    └── session_samples.json
```

**Example unit test:**
```python
import pytest
from ci_shell.config import ConfigManager

def test_config_loading(tmp_path):
    """Test config file loading and validation."""
    config_file = tmp_path / "config.json"
    config_file.write_text('{"default_profile": "dev"}')

    config = ConfigManager(config_file)
    assert config.default_profile == "dev"

def test_config_precedence(tmp_path, monkeypatch):
    """Test environment variable overrides config file."""
    config_file = tmp_path / "config.json"
    config_file.write_text('{"default_profile": "dev"}')

    monkeypatch.setenv('CI_SHELL_PROFILE', 'prod')

    config = ConfigManager(config_file)
    assert config.default_profile == "prod"  # Env var wins
```

### AWS Mocking with moto

**Source:** moto GitHub repository
**Confidence:** HIGH

**moto supports:**
- EC2, S3, DynamoDB, and 100+ AWS services
- Decorator-based mocking (`@mock_aws`)
- Simulates AWS responses locally (no network calls)

**Example:**
```python
import boto3
from moto import mock_aws
import pytest

@mock_aws
def test_session_creation():
    """Test Code Interpreter session creation (mocked)."""
    client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')

    # Note: moto may not support bedrock-agent-runtime yet
    # In that case, mock the client directly with unittest.mock
    response = client.create_code_interpreter_session(
        codeInterpreterConfiguration={
            'codeInterpreter': 'ci-test123'
        }
    )

    assert 'sessionId' in response
```

**Limitation:** moto may not support all AWS services, especially newer ones like Bedrock Agent Runtime. In that case, use `unittest.mock`:

```python
from unittest.mock import Mock, patch
import pytest

@patch('boto3.client')
def test_session_creation_with_mock(mock_client):
    """Test session creation with manual mock."""
    mock_bedrock = Mock()
    mock_bedrock.create_code_interpreter_session.return_value = {
        'sessionId': 'sess-abc123',
        'expiresAt': '2026-02-20T02:30:00Z'
    }
    mock_client.return_value = mock_bedrock

    # Test code here
    from ci_shell.session import SessionManager
    manager = SessionManager(config={})
    session = manager.create_session('ci-test')

    assert session['sessionId'] == 'sess-abc123'
    mock_bedrock.create_code_interpreter_session.assert_called_once()
```

### Integration Testing (Real AWS)

**Approach:** Optional tests that run against real AWS (gated by environment variable).

```python
import pytest
import os

@pytest.mark.skipif(
    os.getenv('CI_SHELL_INTEGRATION_TEST') != 'true',
    reason="Integration tests disabled. Set CI_SHELL_INTEGRATION_TEST=true to enable."
)
def test_real_session_creation():
    """Test real AWS session creation (requires AWS credentials)."""
    from ci_shell.session import SessionManager

    # Use test CI ID from environment
    ci_id = os.getenv('CI_SHELL_TEST_CI_ID')
    if not ci_id:
        pytest.skip("CI_SHELL_TEST_CI_ID not set")

    manager = SessionManager(config={'ci_id': ci_id, 'region': 'us-west-2'})
    session = manager.create_session()

    assert session is not None
    assert 'sessionId' in session

    # Cleanup
    manager.kill_session(session['sessionId'])
```

### Testing CLI Commands

**Use Click's testing utilities:**

```python
from click.testing import CliRunner
from ci_shell.cli import cli

def test_cli_init_command():
    """Test 'ci-shell init' command."""
    runner = CliRunner()
    with runner.isolated_filesystem():
        result = runner.invoke(cli, ['init', '--ci-id', 'ci-test123'])

        assert result.exit_code == 0
        assert 'Configuration created' in result.output

        # Verify config file created
        config_path = Path.home() / '.config' / 'ci-shell' / 'config.json'
        assert config_path.exists()
```

### Testing Interactive Shell

**Challenge:** REPL interactions are hard to test automatically.

**Approach:**
1. Test REPL initialization/teardown with click-repl's test utilities
2. Test individual command handlers as unit tests
3. Manual testing for UX validation

```python
def test_repl_command_execution(mocker):
    """Test command execution in REPL context."""
    mock_invoke = mocker.patch('ci_shell.client.invoke_code_interpreter')
    mock_invoke.return_value = {
        'output': 'Hello World',
        'exitCode': 0
    }

    from ci_shell.repl import execute_command
    result = execute_command('echo "Hello World"', session_id='sess-test')

    assert result['output'] == 'Hello World'
    mock_invoke.assert_called_once()
```

### Testing Strategy Summary

**Unit tests (pytest):**
- Config parsing/validation
- Session state management
- Command parsing
- Output formatting
- Error handling logic

**Integration tests (moto or mock):**
- AWS session creation (mocked)
- AWS command invocation (mocked)
- Credential chain resolution
- Error response handling

**Integration tests (real AWS):**
- End-to-end session lifecycle (opt-in)
- File transfer (upload/download)
- Real error scenarios

**Manual tests:**
- Terminal rendering
- REPL UX (tab completion, history)
- Cross-platform compatibility

**CI/CD:**
- Run unit + mocked integration tests on every commit
- Run real AWS integration tests nightly (with test CI instance)

## Implementation Recommendations

### Phase 1: MVP (Weeks 1-2)

**Focus:** Core functionality, minimal features

1. **CLI structure (Click):**
   - `ci-shell init` - Initialize configuration
   - `ci-shell start` - Start new session
   - `ci-shell execute <command>` - Run single command
   - `ci-shell kill` - Terminate session

2. **Configuration:**
   - JSON file in `~/.config/ci-shell/config.json`
   - Single profile support
   - Environment variable overrides

3. **Session management:**
   - JSON file storage
   - Create session on first command
   - Basic expiry detection

4. **Distribution:**
   - pip package only
   - Manual `pip install .` for now

### Phase 2: Interactive Shell (Weeks 3-4)

**Focus:** Rich terminal experience

1. **REPL integration (click-repl):**
   - `ci-shell` - Launch interactive shell
   - Command history
   - Basic tab completion

2. **Session resume:**
   - Detect existing session
   - Prompt to resume or create new

3. **Enhanced output:**
   - Color-coded output (stdout vs stderr)
   - Progress indicators for long commands

### Phase 3: File Transfer & Polish (Weeks 5-6)

**Focus:** Complete feature set

1. **File operations:**
   - `ci-shell push <local> <remote>` - Upload file
   - `ci-shell pull <remote> <local>` - Download file
   - REPL commands: `:push`, `:pull`

2. **Multiple profiles:**
   - `ci-shell --profile <name>` - Use specific profile
   - `ci-shell config list` - Show all profiles

3. **Distribution:**
   - Publish to PyPI
   - Create Homebrew formula

4. **Testing:**
   - Comprehensive unit tests
   - Mocked integration tests
   - Optional real AWS tests

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                         ci-shell CLI                         │
│                    (Click + click-repl)                      │
└─────────────────┬───────────────────────────────────────────┘
                  │
                  ├─────────────────────────────────────────────┐
                  │                                             │
         ┌────────▼────────┐                         ┌─────────▼─────────┐
         │  Config Manager │                         │  Session Manager  │
         │                 │                         │                   │
         │  - Load config  │                         │  - Create session │
         │  - Env override │                         │  - Resume session │
         │  - Validate     │                         │  - Track expiry   │
         └────────┬────────┘                         └─────────┬─────────┘
                  │                                             │
                  │                                             │
         ┌────────▼────────────────────────────────────────────▼─────────┐
         │                  AWS Bedrock Client                           │
         │                    (boto3 wrapper)                            │
         │                                                               │
         │  - create_code_interpreter_session()                         │
         │  - invoke_code_interpreter()                                 │
         │  - Credential chain management                               │
         │  - Error handling & retries                                  │
         └────────┬──────────────────────────────────────────────────────┘
                  │
                  │
         ┌────────▼────────────────────────────────────────────┐
         │           AWS Bedrock Agent Runtime API             │
         │                                                      │
         │  - Code Interpreter sessions (8-hour lifespan)      │
         │  - Command execution tools                          │
         │  - File transfer capabilities                       │
         └──────────────────────────────────────────────────────┘

Storage:
  ~/.config/ci-shell/
    ├── config.json        (Configuration)
    ├── sessions.json      (Session state)
    └── history            (Command history)
```

## Open Questions & Future Research

### Questions Requiring Phase-Specific Research

1. **Bedrock Agent Runtime API specifics:**
   - Full list of available invoke tools (executeCommand, readFile, others?)
   - Exact response structure for command execution
   - File transfer API details (size limits, encoding)
   - **Confidence:** LOW (AWS docs not accessible during research)
   - **Action:** Review official AWS Bedrock documentation

2. **Session expiry edge cases:**
   - How does API respond when session expires mid-command?
   - Can sessions be extended before expiry?
   - What happens if CI instance is deleted while session active?
   - **Confidence:** LOW (service-specific behavior)
   - **Action:** Manual testing with real AWS service

3. **Code Interpreter capabilities:**
   - What's the execution environment? (OS, shell, installed tools)
   - File system structure and writable directories
   - Resource limits (memory, CPU, disk)
   - **Confidence:** LOW (requires experimentation)
   - **Action:** Test with real CI instance

4. **Multi-session support:**
   - Should tool support running multiple sessions concurrently?
   - If yes, how to switch between them? (like tmux sessions)
   - **Confidence:** MEDIUM (design decision, not technical limitation)
   - **Action:** Defer until MVP validation

5. **Cross-platform compatibility:**
   - Windows terminal support (cmd.exe vs PowerShell vs WSL)
   - Path handling differences (/ vs \)
   - readline availability on Windows
   - **Confidence:** MEDIUM (Python abstracts most differences)
   - **Action:** Test on Windows during Phase 2

### Known Limitations

1. **moto AWS service coverage:**
   - moto may not support bedrock-agent-runtime API yet
   - Fallback: Use unittest.mock for AWS client mocking
   - Monitor moto releases for Bedrock support

2. **PyInstaller complexity:**
   - Requires per-platform builds
   - Large binary size (includes Python runtime)
   - May need custom build scripts for dependencies
   - Defer until distribution demand justifies effort

3. **Session persistence:**
   - 8-hour session limit is AWS service constraint
   - No way to extend or persist sessions beyond this
   - Tool must handle graceful expiry and recreation

## References

### High Confidence Sources (Official Documentation)

1. **AWS SDK for Python (boto3)**
   - https://aws.amazon.com/sdk-for-python/
   - https://docs.aws.amazon.com/boto3/latest/guide/session.html
   - Coverage: AWS SDK capabilities, credential chain, session management

2. **AWS CLI Configuration**
   - https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-files.html
   - https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-envvars.html
   - Coverage: Config file locations, precedence, environment variables

3. **Python Standard Library**
   - https://docs.python.org/3/library/cmd.html (cmd module)
   - https://docs.python.org/3/library/readline.html (readline)
   - https://docs.python.org/3/library/sqlite3.html (sqlite3)
   - https://docs.python.org/3/library/tempfile.html (tempfile)
   - Coverage: Terminal I/O, database, temporary files

4. **Click Framework**
   - https://click.palletsprojects.com/
   - Coverage: CLI framework architecture, argument parsing

5. **pytest**
   - https://docs.pytest.org/
   - Coverage: Testing framework, fixtures, mocking

### Medium Confidence Sources (Project Documentation)

6. **PyInstaller**
   - https://pyinstaller.org/
   - Coverage: Binary distribution, limitations

7. **moto (AWS mocking)**
   - https://github.com/spulec/moto
   - Coverage: AWS API mocking for testing

8. **click-repl**
   - https://github.com/click-contrib/click-repl
   - Coverage: REPL integration with Click

9. **Node.js REPL**
   - https://nodejs.org/api/repl.html
   - Coverage: Alternative approach comparison

10. **AWS Lambda Powertools**
    - https://github.com/awslabs/aws-lambda-powertools-python
    - Coverage: Security patterns, data masking

### Medium Confidence Sources (Observed Patterns)

11. **AWS CLI v2**
    - https://github.com/aws/aws-cli (v1)
    - https://github.com/aws/aws-cli/tree/v2 (v2)
    - Coverage: Python-based CLI architecture, distribution

12. **GitHub CLI**
    - https://github.com/cli/cli
    - Local system inspection (~/.config/gh/)
    - Coverage: Go-based CLI, XDG compliance

13. **kubectl**
    - https://github.com/kubernetes/kubectl
    - Local system inspection (~/.kube/)
    - Coverage: Go-based CLI, config patterns

14. **Docker CLI**
    - https://github.com/docker/cli
    - Coverage: Go-based CLI architecture

### Low Confidence Sources (General Best Practices)

15. **CLI Guidelines**
    - https://clig.dev/
    - Coverage: CLI UX best practices, error handling principles

### Inaccessible Sources (Failed During Research)

16. **XDG Base Directory Specification**
    - http://specifications.freedesktop.org/basedir/ (redirect failed)
    - Fallback: Observed pattern from gh CLI
    - Coverage: Config file location standards

17. **AWS Bedrock Agent Runtime API**
    - https://docs.aws.amazon.com/bedrock/latest/APIReference/ (redirect/JavaScript only)
    - Coverage: CreateCodeInterpreterSession, InvokeCodeInterpreter APIs
    - **Action required:** Manual review of AWS documentation

## Confidence Summary

| Area | Confidence | Justification |
|------|------------|---------------|
| **Language choice** | HIGH | Official AWS SDK docs, Python stdlib docs, observed AWS CLI v2 pattern |
| **Distribution strategy** | MEDIUM | Based on observed patterns (AWS CLI, gh), but no direct pip vs Homebrew comparison study |
| **Configuration management** | HIGH | AWS CLI precedent, observed gh CLI XDG compliance, clear patterns |
| **Session state storage** | HIGH | Python sqlite3 docs, clear trade-offs between JSON and SQLite |
| **Error recovery** | MEDIUM | General CLI best practices (clig.dev), but no CI-specific error docs |
| **Security considerations** | HIGH | AWS credential chain docs, tempfile security features, Lambda Powertools patterns |
| **Testing strategy** | HIGH | pytest and moto official docs, established Python testing patterns |
| **Bedrock API specifics** | LOW | AWS docs inaccessible, requires manual review |

## Conclusion

**Python with boto3, Click, and prompt_toolkit is the clear choice** for ci-shell. This stack provides:
- Mature AWS integration (boto3)
- Rich terminal UX (prompt_toolkit, click-repl)
- Standard distribution (pip, with Homebrew as secondary)
- Strong testing ecosystem (pytest, moto)
- Security best practices (tempfile, boto3 credential chain)

**Key architecture decisions:**
1. **Language:** Python 3.9+
2. **CLI framework:** Click + click-repl
3. **AWS SDK:** boto3
4. **Distribution:** pip (primary), Homebrew (secondary), PyInstaller (optional)
5. **Configuration:** XDG compliant (~/.config/ci-shell/)
6. **Session state:** JSON (Phase 1), SQLite (if needed)
7. **Testing:** pytest + moto + optional real AWS integration tests

**Implementation is de-risked** with clear patterns from AWS CLI v2, GitHub CLI, and established Python libraries. The main unknowns are Bedrock API specifics, which require hands-on experimentation.

**Next steps:**
1. Review official AWS Bedrock Agent Runtime API documentation
2. Set up development environment (Python 3.9+, boto3, click, pytest)
3. Create prototype with basic session creation and command execution
4. Validate API response structures and error behaviors
5. Build out full feature set following phased roadmap
