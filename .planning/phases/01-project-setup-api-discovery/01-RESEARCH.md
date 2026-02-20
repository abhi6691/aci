# Phase 1: Project Setup + API Discovery - Research

**Researched:** 2026-02-19
**Domain:** Python packaging, AWS Bedrock Agent Runtime API, Configuration management
**Confidence:** HIGH

## Summary

Phase 1 establishes the foundation for ci-shell by creating a pip-installable Python package and discovering the exact boto3 API surface for AWS AgentCore Code Interpreter. Research confirms that Code Interpreter is accessed through the `bedrock-agent-runtime` boto3 client using `invoke_agent()` or `invoke_inline_agent()` methods with the `AMAZON.CodeInterpreter` parent action group signature.

**Key findings:**
1. boto3 client name is `bedrock-agent-runtime` (confirmed via AWS documentation)
2. Code Interpreter is invoked as a parent action group, not a standalone service
3. Python packaging uses pyproject.toml with setuptools or hatchling
4. Click provides robust CLI option handling with precedence control
5. XDG Base Directory (~/.config/ci-shell/) is the modern standard for config storage

**Primary recommendation:** Use Python 3.10+ with pyproject.toml, Click for CLI, boto3 for AWS API access, and JSON config files in ~/.config/ci-shell/.

## Phase Requirements

This research addresses:
- **SETUP-01**: pip install capability (Python packaging research)
- **SETUP-02**: Config file structure (XDG patterns, JSON schema)
- **SETUP-03**: CLI flag override (Click patterns)
- **SETUP-04**: Environment variable override (Click + os.environ patterns)
- **SETUP-05**: boto3 credential chain (boto3 Session patterns)

## Standard Stack

### Core Libraries

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.10+ | Language runtime | Type hints, match statements, modern stdlib |
| boto3 | latest | AWS SDK | Official AWS SDK, mature credential chain |
| click | 8.x | CLI framework | Decorator-based, composable, rich ecosystem |
| pyproject.toml | - | Package metadata | PEP 517/518 standard, replaces setup.py |

### Supporting Libraries

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| prompt-toolkit | 3.x | Interactive shell | Phase 3 (interactive REPL) |
| rich | 13.x | Terminal output | Phase 2+ (formatting, progress) |
| pytest | 7.x | Testing | All phases |
| mypy | 1.x | Type checking | Optional, for strict typing |

### Installation

```bash
# Development environment
pip install -e ".[dev]"

# Runtime dependencies only
pip install ci-shell
```

## Architecture Patterns

### Recommended Project Structure

```
ci-shell/
├── pyproject.toml           # Package metadata, dependencies, entry points
├── README.md                 # User documentation
├── LICENSE                   # License file
├── .gitignore               # Git ignore patterns
├── src/
│   └── ci_shell/            # Source code (src layout)
│       ├── __init__.py      # Package init, version
│       ├── cli.py           # Click CLI entry point
│       ├── config.py        # Configuration management
│       ├── session.py       # Session management (Phase 2)
│       ├── executor.py      # API invocation (Phase 2)
│       └── py.typed         # PEP 561 type marker
└── tests/
    ├── __init__.py
    ├── test_config.py       # Config loading tests
    └── test_cli.py          # CLI argument tests
```

### Pattern 1: Python Package Structure (PEP 517/518)

**What:** Modern Python packaging using pyproject.toml with src layout

**When to use:** All new Python projects, especially CLI tools

**Example pyproject.toml:**

```toml
[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "ci-shell"
version = "0.1.0"
description = "Interactive shell for AWS Bedrock Code Interpreter"
readme = "README.md"
requires-python = ">=3.10"
license = {text = "MIT"}
authors = [
    {name = "Your Name", email = "your.email@example.com"}
]
keywords = ["aws", "bedrock", "code-interpreter", "cli", "shell"]
classifiers = [
    "Development Status :: 3 - Alpha",
    "Intended Audience :: Developers",
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
]
dependencies = [
    "boto3>=1.34.0",
    "click>=8.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-cov>=4.0.0",
    "mypy>=1.0.0",
    "black>=23.0.0",
    "ruff>=0.1.0",
]

[project.scripts]
ci-shell = "ci_shell.cli:main"

[project.urls]
Homepage = "https://github.com/yourusername/ci-shell"
Documentation = "https://github.com/yourusername/ci-shell/blob/main/README.md"
Repository = "https://github.com/yourusername/ci-shell"
Issues = "https://github.com/yourusername/ci-shell/issues"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]

[tool.mypy]
python_version = "3.10"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = false  # Start lenient, tighten later

[tool.black]
line-length = 100
target-version = ['py310']

[tool.ruff]
line-length = 100
select = ["E", "F", "I"]  # pycodestyle, pyflakes, isort
```

**Source:** PEP 517 (build system interface), PEP 518 (pyproject.toml), PEP 621 (project metadata)
**Confidence:** HIGH

### Pattern 2: Click CLI with Configuration Override Precedence

**What:** CLI framework with proper override precedence (CLI flags > env vars > config file > defaults)

**When to use:** Command-line tools requiring flexible configuration

**Example:**

```python
import click
import os
from pathlib import Path
from typing import Optional
import json

class ConfigManager:
    """Manages configuration with proper precedence."""

    def __init__(
        self,
        config_path: Optional[Path] = None,
        ci_id: Optional[str] = None,
        region: Optional[str] = None,
        profile: Optional[str] = None,
    ):
        # 1. Load from config file (lowest precedence)
        self.config_path = config_path or Path.home() / ".config" / "ci-shell" / "config.json"
        self._config = self._load_config_file()

        # 2. Override with environment variables
        self._apply_env_overrides()

        # 3. Override with CLI arguments (highest precedence)
        if ci_id is not None:
            self._config['ci_id'] = ci_id
        if region is not None:
            self._config['region'] = region
        if profile is not None:
            self._config['profile'] = profile

    def _load_config_file(self) -> dict:
        """Load config from JSON file."""
        if not self.config_path.exists():
            return {
                'ci_id': None,
                'region': 'us-west-2',  # Default region
                'profile': 'default',    # Default AWS profile
            }

        with open(self.config_path, 'r') as f:
            return json.load(f)

    def _apply_env_overrides(self):
        """Apply environment variable overrides."""
        if env_ci_id := os.getenv('CI_SHELL_CI_ID'):
            self._config['ci_id'] = env_ci_id
        if env_region := os.getenv('AWS_REGION'):
            self._config['region'] = env_region
        if env_profile := os.getenv('AWS_PROFILE'):
            self._config['profile'] = env_profile

    def get(self, key: str, default=None):
        """Get configuration value."""
        return self._config.get(key, default)


@click.command()
@click.option(
    '--ci-id',
    envvar='CI_SHELL_CI_ID',
    help='Code Interpreter ID (overrides config file)',
)
@click.option(
    '--region',
    envvar='AWS_REGION',
    default='us-west-2',
    help='AWS region (overrides config file)',
)
@click.option(
    '--profile',
    envvar='AWS_PROFILE',
    default='default',
    help='AWS profile name (overrides config file)',
)
@click.option(
    '--config',
    type=click.Path(exists=True, path_type=Path),
    help='Path to config file (default: ~/.config/ci-shell/config.json)',
)
def main(ci_id: Optional[str], region: str, profile: str, config: Optional[Path]):
    """CI Shell - Interactive shell for AWS Code Interpreter"""

    # Initialize config with precedence
    cfg = ConfigManager(
        config_path=config,
        ci_id=ci_id,
        region=region,
        profile=profile,
    )

    click.echo(f"Using CI ID: {cfg.get('ci_id')}")
    click.echo(f"Using Region: {cfg.get('region')}")
    click.echo(f"Using Profile: {cfg.get('profile')}")

    # TODO: Start shell with configuration
```

**Source:** Click documentation, AWS CLI precedence patterns
**Confidence:** HIGH

### Pattern 3: XDG Base Directory Compliance

**What:** Store configuration in ~/.config/ci-shell/ following XDG Base Directory Specification

**When to use:** All Linux/macOS CLI tools that need configuration storage

**Directory structure:**

```python
from pathlib import Path
import os

def get_config_dir() -> Path:
    """Get XDG-compliant config directory."""
    xdg_config_home = os.getenv('XDG_CONFIG_HOME')
    if xdg_config_home:
        config_dir = Path(xdg_config_home) / 'ci-shell'
    else:
        config_dir = Path.home() / '.config' / 'ci-shell'

    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir

def get_data_dir() -> Path:
    """Get XDG-compliant data directory."""
    xdg_data_home = os.getenv('XDG_DATA_HOME')
    if xdg_data_home:
        data_dir = Path(xdg_data_home) / 'ci-shell'
    else:
        data_dir = Path.home() / '.local' / 'share' / 'ci-shell'

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir

# Usage
CONFIG_FILE = get_config_dir() / 'config.json'
HISTORY_FILE = get_data_dir() / 'history'
```

**Example config.json:**

```json
{
  "ci_id": "ci-abc123def456",
  "region": "us-west-2",
  "profile": "default",
  "preferences": {
    "auto_resume": true,
    "confirm_kill": true,
    "history_size": 1000
  }
}
```

**Source:** GitHub CLI (uses ~/.config/gh/), AWS CLI (uses ~/.aws/)
**Confidence:** HIGH

### Pattern 4: boto3 Session Management

**What:** Use boto3.Session for AWS credential chain and client creation

**When to use:** All AWS API interactions

**Example:**

```python
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, NoCredentialsError

class AWSClientManager:
    """Manages boto3 clients with proper credential chain."""

    def __init__(self, region: str, profile: str):
        self.region = region
        self.profile = profile
        self._session = None
        self._client = None

    @property
    def session(self) -> boto3.Session:
        """Get or create boto3 session."""
        if self._session is None:
            try:
                self._session = boto3.Session(
                    profile_name=self.profile,
                    region_name=self.region,
                )
            except Exception as e:
                raise RuntimeError(f"Failed to create boto3 session: {e}")
        return self._session

    @property
    def bedrock_agent_runtime(self):
        """Get bedrock-agent-runtime client."""
        if self._client is None:
            config = Config(
                region_name=self.region,
                retries={
                    'max_attempts': 3,
                    'mode': 'adaptive',
                },
                connect_timeout=60,
                read_timeout=60,
            )

            try:
                self._client = self.session.client(
                    'bedrock-agent-runtime',
                    config=config,
                )
            except NoCredentialsError:
                raise RuntimeError(
                    "AWS credentials not found. "
                    "Run 'aws configure' or set AWS_PROFILE environment variable."
                )

        return self._client

    def test_credentials(self) -> bool:
        """Test if AWS credentials are valid."""
        try:
            # Try to get caller identity
            sts = self.session.client('sts')
            sts.get_caller_identity()
            return True
        except (ClientError, NoCredentialsError):
            return False
```

**Source:** boto3 documentation, botocore.config reference
**Confidence:** HIGH

### Anti-Patterns to Avoid

- **Don't use setup.py alone**: pyproject.toml is the modern standard (PEP 517/518)
- **Don't hardcode paths**: Use XDG_CONFIG_HOME and XDG_DATA_HOME environment variables
- **Don't store AWS credentials**: Always use boto3's credential chain
- **Don't shell out to AWS CLI**: Use boto3 directly for better error handling and performance
- **Don't use global click.Context**: Pass config explicitly to avoid hidden dependencies

## API Surface Research

### boto3 Client Name: bedrock-agent-runtime

**Confidence:** HIGH
**Source:** AWS documentation search results, api-surface.md research

The Code Interpreter is accessed through the **bedrock-agent-runtime** boto3 client, NOT a separate bedrock-agentcore or bedrock-code-interpreter client.

**Client creation:**

```python
import boto3

client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')
```

### Invocation Methods

**Two primary methods:**

1. **invoke_agent()** - For pre-configured agents
2. **invoke_inline_agent()** - For inline agent configuration (recommended for ci-shell)

**invoke_inline_agent structure:**

```python
response = client.invoke_inline_agent(
    sessionId='string',                    # Required: session identifier
    foundationModel='string',              # Required: e.g., 'anthropic.claude-3-5-sonnet-20241022-v2:0'
    instruction='string',                  # Required: agent instructions (min 40 chars)
    inputText='string',                    # User input/command
    actionGroups=[                         # Action groups including Code Interpreter
        {
            'actionGroupName': 'CodeInterpreter',
            'parentActionGroupSignature': 'AMAZON.CodeInterpreter',
        }
    ],
    inlineSessionState={                   # Optional session state
        'files': [...],                    # Input files
        'sessionAttributes': {...},
    },
    enableTrace=True,                      # Enable trace events
    idleSessionTTLInSeconds=3600,         # Session timeout (default: 3600)
)
```

**Key parameters:**
- `parentActionGroupSignature: 'AMAZON.CodeInterpreter'` - This is the magic value that enables Code Interpreter
- `enableTrace=True` - Returns detailed execution traces including code executed
- `sessionId` - Persists across requests for multi-turn conversation

**Source:** AWS Bedrock API Reference (InvokeInlineAgent), prior-art.md, api-surface.md
**Confidence:** HIGH

### Response Stream Structure

The response is an EventStream with multiple event types:

```python
# Process event stream
event_stream = response['completion']
for event in event_stream:
    if 'chunk' in event:
        # Agent response text
        print(event['chunk']['bytes'].decode('utf-8'))

    elif 'trace' in event:
        # Execution trace (includes code executed and output)
        trace = event['trace']['trace']
        if 'orchestrationTrace' in trace:
            orch = trace['orchestrationTrace']
            if 'observation' in orch:
                obs = orch['observation']
                if 'codeInterpreterInvocationOutput' in obs:
                    output = obs['codeInterpreterInvocationOutput']
                    print(f"Execution output: {output['executionOutput']}")
                    if output.get('executionError'):
                        print(f"Error: {output['executionError']}")

    elif 'files' in event:
        # Generated files (e.g., plots, data files)
        for file in event['files']['files']:
            print(f"Generated file: {file['name']}")
            # file['bytes'] contains the file content
```

**Event types:**
- `chunk` - Agent response text with attribution
- `trace` - Orchestration trace (code execution details)
- `files` - Generated files from code execution
- Exception events - Various error types

**Source:** api-surface.md (comprehensive EventStream documentation)
**Confidence:** HIGH

### Session Management

**Session Lifecycle APIs:**

```python
# Create session
response = client.create_session(
    sessionId='my-session-id',           # Optional: auto-generated if not provided
    idleSessionTTLInSeconds=3600,        # Default: 3600 (1 hour)
)

# Get session details
response = client.get_session(
    sessionId='my-session-id',
)

# End session
response = client.end_session(
    sessionId='my-session-id',
)
```

**Session constraints:**
- Maximum 25 concurrent sessions per AWS account
- Sessions expire after idleSessionTTLInSeconds (default: 3600s = 1 hour)
- Session ID pattern: `[0-9a-zA-Z._:-]+` (2-100 characters)

**Source:** api-surface.md (Section 1: Session Lifecycle APIs)
**Confidence:** HIGH

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CLI argument parsing | Manual sys.argv parsing | Click | Automatic help, validation, type conversion |
| AWS credential management | Manual credential file reading | boto3.Session | Standard credential chain, IAM role support, SSO |
| Configuration merging | Manual dict merging | Click + os.environ | Proper precedence, type conversion, validation |
| Package installation | setup.py only | pyproject.toml | Modern standard, better dependency resolution |
| JSON config validation | Manual dict validation | Pydantic (optional) | Type safety, auto-validation, clear errors |

**Key insight:** Python ecosystem has mature libraries for all common CLI patterns. Custom solutions introduce bugs and maintenance burden.

## Common Pitfalls

### Pitfall 1: Using setup.py Without pyproject.toml

**What goes wrong:** setup.py alone is deprecated; pip may not build correctly in isolated environments

**Why it happens:** Legacy tutorials and examples still use setup.py

**How to avoid:** Use pyproject.toml with setuptools backend. Keep setup.py only if needed for complex builds.

**Warning signs:**
- pip install shows "Preparing metadata with setup.py"
- Build failures in virtual environments
- Missing dependencies in editable installs

### Pitfall 2: Incorrect Configuration Precedence

**What goes wrong:** CLI flags don't override environment variables, or environment variables don't override config file

**Why it happens:** Loading config in wrong order or not checking for None vs. unset

**How to avoid:** Load in order: config file → env vars → CLI args. Use `is not None` checks for CLI args.

**Example of bug:**

```python
# WRONG - CLI default overwrites everything
@click.option('--region', default='us-west-2')
def main(region):
    config = load_config_file()
    # region is always 'us-west-2' even if config file says 'us-east-1'
    use_region = region or config.get('region')

# CORRECT - Check if explicitly provided
@click.option('--region', default=None)
def main(region):
    config = load_config_file()
    use_region = region if region is not None else config.get('region', 'us-west-2')
```

### Pitfall 3: Not Handling Missing AWS Credentials

**What goes wrong:** Cryptic boto3 errors when credentials not configured

**Why it happens:** boto3 throws NoCredentialsError which isn't user-friendly

**How to avoid:** Catch NoCredentialsError and provide actionable error message

**Example:**

```python
from botocore.exceptions import NoCredentialsError

try:
    client = boto3.client('bedrock-agent-runtime')
except NoCredentialsError:
    click.echo(
        "AWS credentials not found. Configure credentials using one of:\n"
        "  1. Run 'aws configure'\n"
        "  2. Set AWS_PROFILE environment variable\n"
        "  3. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY\n"
        "  4. Use IAM role (if running on EC2/ECS)",
        err=True,
    )
    sys.exit(2)
```

### Pitfall 4: Flat Package Structure

**What goes wrong:** Import issues, namespace pollution, harder to test

**Why it happens:** Putting all code in project root instead of src/ layout

**How to avoid:** Use src/ layout with single top-level package

**Correct structure:**
```
ci-shell/
├── src/
│   └── ci_shell/    # All code here
│       ├── __init__.py
│       └── cli.py
└── tests/           # Tests import from ci_shell
```

**Source:** Python Packaging User Guide (src layout), PEP 420 (namespace packages)
**Confidence:** HIGH

### Pitfall 5: Not Using Entry Points

**What goes wrong:** Users can't run tool after installation

**Why it happens:** Forgetting to define console_scripts in pyproject.toml

**How to avoid:** Always define entry points in [project.scripts]

**Example:**

```toml
[project.scripts]
ci-shell = "ci_shell.cli:main"
```

This creates a `ci-shell` command that calls `main()` in ci_shell/cli.py.

## Code Examples

### Minimal Viable CLI (Phase 1 Target)

```python
# src/ci_shell/__init__.py
"""CI Shell - Interactive shell for AWS Code Interpreter"""

__version__ = "0.1.0"
```

```python
# src/ci_shell/cli.py
import click
import sys
from pathlib import Path
from typing import Optional

from .config import ConfigManager

@click.command()
@click.version_option()
@click.option(
    '--ci-id',
    envvar='CI_SHELL_CI_ID',
    help='Code Interpreter ID',
)
@click.option(
    '--region',
    envvar='AWS_REGION',
    help='AWS region',
)
@click.option(
    '--profile',
    envvar='AWS_PROFILE',
    help='AWS profile name',
)
@click.option(
    '--config',
    type=click.Path(path_type=Path),
    help='Path to config file',
)
def main(
    ci_id: Optional[str],
    region: Optional[str],
    profile: Optional[str],
    config: Optional[Path],
):
    """CI Shell - Interactive shell for AWS Code Interpreter"""

    # Load configuration with precedence
    try:
        cfg = ConfigManager(
            config_path=config,
            ci_id=ci_id,
            region=region,
            profile=profile,
        )
    except Exception as e:
        click.echo(f"Configuration error: {e}", err=True)
        sys.exit(1)

    # Validate required configuration
    if not cfg.get('ci_id'):
        click.echo(
            "Error: Code Interpreter ID not configured.\n"
            "Set via:\n"
            "  --ci-id flag\n"
            "  CI_SHELL_CI_ID environment variable\n"
            "  ci_id in ~/.config/ci-shell/config.json",
            err=True,
        )
        sys.exit(1)

    click.echo(f"CI Shell v{__version__}")
    click.echo(f"Code Interpreter: {cfg.get('ci_id')}")
    click.echo(f"Region: {cfg.get('region')}")
    click.echo(f"Profile: {cfg.get('profile')}")
    click.echo("\nType 'exit' to quit.")

    # TODO Phase 2: Start interactive session
    click.echo("\nInteractive shell not yet implemented.")

if __name__ == '__main__':
    main()
```

```python
# src/ci_shell/config.py
import json
import os
from pathlib import Path
from typing import Optional

def get_config_dir() -> Path:
    """Get XDG-compliant config directory."""
    xdg_config_home = os.getenv('XDG_CONFIG_HOME')
    if xdg_config_home:
        config_dir = Path(xdg_config_home) / 'ci-shell'
    else:
        config_dir = Path.home() / '.config' / 'ci-shell'

    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


class ConfigManager:
    """Manages configuration with proper precedence."""

    DEFAULT_REGION = 'us-west-2'
    DEFAULT_PROFILE = 'default'

    def __init__(
        self,
        config_path: Optional[Path] = None,
        ci_id: Optional[str] = None,
        region: Optional[str] = None,
        profile: Optional[str] = None,
    ):
        # 1. Load from config file (lowest precedence)
        self.config_path = config_path or (get_config_dir() / 'config.json')
        self._config = self._load_config_file()

        # 2. Override with environment variables
        self._apply_env_overrides()

        # 3. Override with CLI arguments (highest precedence)
        if ci_id is not None:
            self._config['ci_id'] = ci_id
        if region is not None:
            self._config['region'] = region
        if profile is not None:
            self._config['profile'] = profile

    def _load_config_file(self) -> dict:
        """Load config from JSON file."""
        if not self.config_path.exists():
            return {
                'ci_id': None,
                'region': self.DEFAULT_REGION,
                'profile': self.DEFAULT_PROFILE,
            }

        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
                # Ensure required keys exist
                config.setdefault('region', self.DEFAULT_REGION)
                config.setdefault('profile', self.DEFAULT_PROFILE)
                return config
        except (json.JSONDecodeError, IOError) as e:
            raise RuntimeError(f"Failed to load config from {self.config_path}: {e}")

    def _apply_env_overrides(self):
        """Apply environment variable overrides."""
        if env_ci_id := os.getenv('CI_SHELL_CI_ID'):
            self._config['ci_id'] = env_ci_id
        if env_region := os.getenv('AWS_REGION'):
            self._config['region'] = env_region
        if env_profile := os.getenv('AWS_PROFILE'):
            self._config['profile'] = env_profile

    def get(self, key: str, default=None):
        """Get configuration value."""
        return self._config.get(key, default)

    def save(self):
        """Save current configuration to file."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, 'w') as f:
            json.dump(self._config, f, indent=2)
```

**Source:** Click documentation, XDG Base Directory patterns
**Confidence:** HIGH

### Testing Configuration Precedence

```python
# tests/test_config.py
import pytest
import json
from pathlib import Path
from ci_shell.config import ConfigManager

def test_config_file_loading(tmp_path):
    """Test config loads from file."""
    config_file = tmp_path / 'config.json'
    config_file.write_text(json.dumps({
        'ci_id': 'ci-from-file',
        'region': 'us-east-1',
    }))

    cfg = ConfigManager(config_path=config_file)
    assert cfg.get('ci_id') == 'ci-from-file'
    assert cfg.get('region') == 'us-east-1'
    assert cfg.get('profile') == 'default'  # Default value

def test_env_var_overrides_file(tmp_path, monkeypatch):
    """Test environment variables override config file."""
    config_file = tmp_path / 'config.json'
    config_file.write_text(json.dumps({
        'ci_id': 'ci-from-file',
        'region': 'us-east-1',
    }))

    monkeypatch.setenv('CI_SHELL_CI_ID', 'ci-from-env')
    monkeypatch.setenv('AWS_REGION', 'us-west-2')

    cfg = ConfigManager(config_path=config_file)
    assert cfg.get('ci_id') == 'ci-from-env'  # Env wins
    assert cfg.get('region') == 'us-west-2'   # Env wins

def test_cli_arg_overrides_all(tmp_path, monkeypatch):
    """Test CLI arguments override everything."""
    config_file = tmp_path / 'config.json'
    config_file.write_text(json.dumps({
        'ci_id': 'ci-from-file',
        'region': 'us-east-1',
    }))

    monkeypatch.setenv('CI_SHELL_CI_ID', 'ci-from-env')

    cfg = ConfigManager(
        config_path=config_file,
        ci_id='ci-from-cli',  # Highest precedence
    )
    assert cfg.get('ci_id') == 'ci-from-cli'  # CLI wins

def test_missing_config_file_uses_defaults(tmp_path):
    """Test defaults when config file doesn't exist."""
    config_file = tmp_path / 'nonexistent.json'

    cfg = ConfigManager(config_path=config_file)
    assert cfg.get('ci_id') is None
    assert cfg.get('region') == 'us-west-2'  # Default
    assert cfg.get('profile') == 'default'   # Default
```

**Source:** pytest documentation, Click testing utilities
**Confidence:** HIGH

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| setup.py | pyproject.toml | PEP 517/518 (2017) | Better dependency resolution, isolated builds |
| argparse | Click/Typer | ~2014 (Click) | Declarative, composable, better UX |
| Manual config precedence | Click envvar parameter | Click 7.0+ | Automatic env var handling |
| flat package | src/ layout | Python Packaging Guide | Prevents import issues, clearer separation |
| AWS CLI subprocess | boto3 direct | Always recommended | Better error handling, no parsing |

**Deprecated/outdated:**
- `setup.py` alone (still works but discouraged for new projects)
- `pkg_resources` (use `importlib.metadata` in Python 3.8+)
- `distutils` (removed in Python 3.12)

## Open Questions

### 1. Exact Code Interpreter Execution Model

**What we know:**
- Code Interpreter is invoked via `AMAZON.CodeInterpreter` parent action group
- Responses include `codeInterpreterInvocationOutput` with execution results
- Sessions support file uploads (max 5 files, 10MB total)

**What's unclear:**
- How are print statements vs return values differentiated in output?
- Can we install packages at runtime (pip install)?
- What's the execution timeout (documented as configurable but no default value)?
- Are there pre-installed packages?

**Recommendation:** Phase 2 research will test these empirically with real API calls

**Confidence:** MEDIUM

### 2. Session Persistence Across Invocations

**What we know:**
- Sessions have idleSessionTTLInSeconds (default 3600)
- Sessions persist conversation history
- Max 25 concurrent sessions per account

**What's unclear:**
- Do files persist across invocations within same session?
- Is there a working directory concept?
- Can environment variables be set per-session?

**Recommendation:** Test with multi-turn conversations in Phase 2

**Confidence:** MEDIUM

### 3. Error Response Structures

**What we know:**
- executionError field contains error messages
- executionTimeout boolean flag indicates timeout
- API exceptions follow standard boto3 patterns

**What's unclear:**
- Do we get stack traces for Python exceptions?
- How are stderr vs stdout differentiated?
- What error codes are returned for different failure modes?

**Recommendation:** Build error handling test suite in Phase 2

**Confidence:** LOW

## Sources

### Primary (HIGH confidence)

- AWS Bedrock API Reference: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeInlineAgent.html
- Python Packaging User Guide: https://packaging.python.org/
- PEP 517 (Build System Interface): https://peps.python.org/pep-0517/
- PEP 518 (pyproject.toml): https://peps.python.org/pep-0518/
- PEP 621 (Project Metadata): https://peps.python.org/pep-0621/
- Click Documentation: https://click.palletsprojects.com/
- boto3 Documentation: https://boto3.amazonaws.com/v1/documentation/api/latest/index.html

### Secondary (MEDIUM confidence)

- api-surface.md: Comprehensive research on bedrock-agent-runtime APIs
- cli-patterns.md: Python CLI framework patterns and best practices
- ARCHITECTURE.md: Language choice and distribution strategy
- prior-art.md: Existing Code Interpreter wrappers and patterns

### Tertiary (LOW confidence)

- XDG Base Directory Specification (inferred from gh CLI behavior)
- Code Interpreter execution environment (requires empirical testing)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH - All libraries are mature and well-documented
- Architecture patterns: HIGH - Based on official documentation and established patterns
- API surface: HIGH - Confirmed via AWS documentation and existing research
- Configuration patterns: HIGH - Based on Click docs and XDG standard
- Execution details: MEDIUM-LOW - Some details require empirical testing

**Research date:** 2026-02-19
**Valid until:** 60 days (stable technologies, but AWS API may evolve)

---

## Phase 1 Success Criteria Mapping

This research enables implementation of all Phase 1 requirements:

| Requirement | Research Support |
|-------------|-----------------|
| SETUP-01: pip install | pyproject.toml structure, entry points pattern |
| SETUP-02: Config file | XDG directory patterns, JSON schema example |
| SETUP-03: CLI flags | Click option patterns with override precedence |
| SETUP-04: Env vars | ConfigManager with env var override |
| SETUP-05: boto3 credentials | boto3.Session credential chain patterns |

**Research complete. Ready for planning.**
