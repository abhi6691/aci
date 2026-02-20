# Prior Art Research: Code Interpreter CLI Tools

**Project:** Code Interpreter Shell (ci-shell)
**Researched:** 2026-02-19
**Confidence:** MEDIUM

## Executive Summary

This research examines existing tools, patterns, and implementations that wrap remote code execution services into interactive CLI experiences. Key findings:

1. **One direct precedent exists**: The MCP server for AWS Bedrock AgentCore CodeInterpreter demonstrates the API patterns we'll use
2. **Similar remote shell patterns**: AWS SSM Session Manager provides a proven architecture for interactive remote sessions via stdio streaming
3. **CLI framework options**: Python has mature libraries (Click, prompt-toolkit) for building interactive CLIs, but AWS CLI plugin architecture is complex and not recommended
4. **boto3 is the clear choice**: Direct boto3 usage is more reliable and flexible than shelling out to AWS CLI
5. **REPL patterns**: IPython provides proven patterns for building interactive Python REPLs with history, completion, and advanced features

## 1. Existing Code Interpreter Wrappers

### code-interpreter-mcp-server (HIGH confidence)

**Project:** https://github.com/jariy17/code-interpreter-mcp-server
**Status:** Active (updated 17 days ago as of 2026-02-02)
**Language:** TypeScript/Node.js

**What it does:**
- Wraps AWS Bedrock AgentCore's CodeInterpreter into a Model Context Protocol (MCP) server
- Enables secure code execution (Python, JavaScript, TypeScript) in sandboxed environments
- Provides 10 tools: code execution, shell commands, file operations, session management
- Integrates with Claude Desktop via MCP

**Key Implementation Details:**

```typescript
// Dependencies
- @modelcontextprotocol/sdk: ^1.0.0
- bedrock-agentcore: ^0.2.0  // Note: This is NOT the official AWS SDK
- zod: ^4.3.6
```

**Architecture:**
1. Uses `bedrock-agentcore/code-interpreter` client (third-party abstraction)
2. Configurable AWS region (defaults to us-west-2)
3. Session-based interaction model:
   - `start_session` - Creates sessions with timeout config (default 900s)
   - `stop_session` - Terminates active session
   - `get_session` - Retrieves session metadata
   - `list_sessions` - Enumerates all sessions
4. Supports user confirmation flows via "elicitation"
5. Stdio transport for MCP protocol

**Relevance:** This is our most direct precedent. It demonstrates:
- Session lifecycle management patterns
- How to wrap AgentCore Code Interpreter APIs
- Interactive confirmation workflows
- File operations within sandbox

**Limitations:**
- Uses non-official `bedrock-agentcore` npm package (not AWS-maintained)
- Node.js implementation (we want Python)
- MCP protocol wrapper (we want direct REPL)

### AWS Bedrock AgentCore Fullstack Template (MEDIUM confidence)

**Project:** https://github.com/awslabs/fullstack-solution-template-for-agentcore
**Status:** Active (309 stars)
**Language:** TypeScript

**What it does:**
- Full-stack solution template for production AgentCore deployments
- Includes Code Interpreter integration via `code_interpreter_tools.py` module
- React frontend + FastAPI/CDK backend
- Four-layer Cognito authentication architecture

**Relevance:** Shows production patterns for:
- Session state persistence
- Tool module organization
- Authentication integration

**Limitations:**
- Focused on web applications, not CLI
- Heavy infrastructure (CDK, Amplify, Cognito)
- Not applicable to our lightweight CLI use case

### Other GitHub Projects (LOW confidence)

Several other projects reference AgentCore Code Interpreter but don't provide CLI wrappers:
- `agentcore-demo` (talchaimdamri) - Demo with browser automation
- `bedrock-agentcore-data-weaver` (s-abinash) - FastAPI + Vue for tabular data
- `sample-strands-agentcore-starter` (aws-samples) - Full-stack starter with Strands SDK

**Verdict:** No other direct CLI wrapper precedents found.

## 2. Similar Remote Shell Wrappers

### AWS SSM Session Manager (HIGH confidence)

**Documentation:** https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html

**Architecture:**

```
Local Machine (your terminal)
    ↓ stdin/stdout/stderr streaming
Session Manager Plugin (local binary)
    ↓ encrypted via TLS
AWS Systems Manager Endpoints
    ↓ via SSM Agent
Target Node (bash/PowerShell execution)
```

**Key Patterns:**

1. **Stdio Streaming**: The Session Manager Plugin handles bidirectional I/O between local terminal and AWS endpoints
2. **Plugin Architecture**: Separate local binary (`session-manager-plugin`) handles protocol translation
3. **API Pattern**:
   ```bash
   aws ssm start-session \
       --target instance-id \
       --document-name DocumentName \
       --parameters '{"key":["value"]}'
   ```
4. **Zero-Trust Security**: No SSH keys, no open ports, all via IAM
5. **Session Types**: Interactive shell, port forwarding, SSH tunneling, remote host forwarding

**Relevance for our project:**
- **Streaming I/O model**: We need similar stdin/stdout handling for interactive shell
- **Session lifecycle**: start-session → interact → end-session pattern applicable
- **AWS authentication**: SSM uses IAM; we'll use same for AgentCore
- **Local plugin pattern**: Could build similar "ci-shell-plugin" if needed

**Implementation Note:** The AWS CLI's SSM integration is a **customization**, not a plugin. Located in `awscli/customizations/sessionmanager/`.

### Docker exec (MEDIUM confidence)

**Documentation:** https://docs.docker.com/engine/api/

**What it does:**
- Executes commands in running containers with interactive TTY support
- Pattern: `docker exec -it container_id /bin/bash`

**Architecture:**
1. Docker client calls Docker Engine API
2. API creates exec instance with stdin/stdout/stderr streams
3. If `-t` flag: allocates pseudo-TTY
4. If `-i` flag: keeps stdin open
5. Streams are multiplexed over HTTP

**Relevance:**
- Proven pattern for remote interactive execution
- TTY allocation for interactive sessions
- Stream multiplexing over HTTP/REST API

**Difference from our use case:**
- Docker uses long-lived containers; Code Interpreter uses sessions
- We don't need TTY (Python REPL handles that)
- Our "container" is AWS-managed sandbox

### Google Cloud Shell (MEDIUM confidence)

**Documentation:** https://docs.cloud.google.com/shell/docs/how-cloud-shell-works

**Architecture:**
- Provisions Debian Linux VM per user, per session
- Docker containers run on allocated VM
- 5 GB persistent home directory
- 1-hour inactivity timeout
- Pre-configured gcloud CLI and environment variables

**Access Points:**
- Browser (https://shell.azure.com)
- Mobile app
- VS Code extension
- CLI documentation integration

**Relevance:**
- Similar session-based model (VM per user)
- Persistent storage between sessions
- Pre-authenticated environment

**Difference:** Google Cloud Shell is primarily web-based. No direct CLI access found.

### Azure Cloud Shell (MEDIUM confidence)

**Documentation:** https://learn.microsoft.com/en-us/azure/cloud-shell/overview

**Architecture:**
- Browser-accessible terminal (Bash or PowerShell)
- Temporary host per session, per user
- 20-minute inactivity timeout
- 5 GB persistent file share in `$HOME`

**Access Points:**
- Azure Portal (https://portal.azure.com)
- Azure CLI documentation
- Azure PowerShell documentation
- Azure mobile app
- VS Code Azure Account extension

**Relevance:**
- Session-based model with persistence
- Free compute, paid storage
- Multi-access-point design

**Difference:** Like Google Cloud Shell, primarily web/browser-based. No CLI wrapper found.

## 3. AWS CLI Plugin Patterns

### Official Plugin Architecture (LOW confidence - not recommended)

**Documentation:** Attempted https://docs.aws.amazon.com/cli/latest/userguide/cli-usage-plugins.html (redirect page, content unavailable)

**GitHub Investigation:** https://github.com/aws/aws-cli

**Findings:**

1. **AWS CLI v1 vs v2**: v1 is in maintenance mode (EOL July 15, 2026). v2 is current.

2. **Customizations, not plugins**: AWS CLI uses "customizations" rather than traditional plugins:
   - Located in `awscli/customizations/`
   - SSM Session Manager is a customization: `awscli/customizations/sessionmanager/`
   - Customizations use event-based hooks

3. **Event System Pattern**:
   - Commands emit events: "building-command-table", "operation-args-parsed", "calling-command"
   - Customizations register handlers for these events
   - Allows interception and modification of behavior

4. **Configuration Chaining**:
   - Multiple provider layers: environment vars, config file, instance variables, IMDS
   - `parsed_globals` object holds resolved configuration

5. **Interactive Commands** (e.g., `aws configure`):
   - Uses `InteractivePrompter` class
   - Pattern: differentiate between user change (value) and no change (None)
   - Writes to separate files: `~/.aws/credentials` (sensitive) and `~/.aws/config` (general)

**Recommendation: DO NOT BUILD AS AWS CLI PLUGIN**

**Reasons:**
1. **Complexity**: Plugin/customization system is internal, not well-documented for external use
2. **Maintenance burden**: Tied to AWS CLI internals that may change
3. **Limited benefit**: We don't need AWS CLI's multi-service orchestration
4. **Installation friction**: Users would need both AWS CLI + our plugin
5. **Precedent**: No AgentCore CLI tools exist as AWS CLI plugins

**Better approach:** Build standalone Python CLI with boto3.

## 4. boto3 vs AWS CLI Subprocess

### boto3 Direct Usage (HIGH confidence - RECOMMENDED)

**Package:** https://pypi.org/project/boto3/
**Status:** Production/Stable (GA since 2015-06-22)

**Advantages:**

1. **Stability**: Mature, production-grade library with active maintenance
2. **Python version support**: Python 3.9+ (3.9 support ends April 2026)
3. **Error handling**: Native Python exceptions, full control over retry logic
4. **Streaming**: Built-in support for streaming responses
5. **Type safety**: Can use type hints, mypy integration
6. **Testing**: Easy to mock boto3 clients for unit tests
7. **Configuration**: Comprehensive via `botocore.config.Config`:
   ```python
   from botocore.config import Config

   config = Config(
       region_name='us-west-2',
       retries={
           'total_max_attempts': 5,
           'mode': 'adaptive'  # adaptive, standard, legacy
       },
       connect_timeout=60,
       read_timeout=60,
       max_pool_connections=10
   )

   client = boto3.client('bedrock-agent-runtime', config=config)
   ```

8. **Session management**: boto3.Session for credential/config isolation
9. **Resource vs Client**: Low-level client API or high-level resource API

**Disadvantages:**
- More verbose than shell commands for one-off operations
- Requires learning boto3 API structure

### AWS CLI Subprocess (MEDIUM confidence - NOT RECOMMENDED)

**Approach:** Shell out to `aws` CLI commands via `subprocess.run()`

**Advantages:**
1. **Simplicity**: One-line commands for simple operations
2. **Feature parity**: Access to any AWS CLI capability
3. **No code changes**: AWS CLI updates automatically benefit app

**Disadvantages:**
1. **Dependency**: Requires AWS CLI installed + configured on user's system
2. **Error handling**: Parsing stderr/stdout strings is fragile
3. **Output parsing**: JSON parsing from stdout with error cases
4. **Performance**: Process spawning overhead for each call
5. **Testing**: Hard to mock subprocess calls cleanly
6. **Credential management**: Relies on AWS CLI credential chain, not controllable from Python
7. **Streaming**: Difficult to handle streaming responses interactively
8. **Version drift**: Different AWS CLI versions may have different output formats

**Example of fragility:**
```python
# Fragile subprocess approach
result = subprocess.run(
    ['aws', 'bedrock-agent-runtime', 'create-session', '--agent-id', agent_id],
    capture_output=True,
    text=True
)
if result.returncode != 0:
    # What kind of error? Credential? Throttling? Service error?
    # Have to parse stderr string...
    raise Exception(result.stderr)
data = json.loads(result.stdout)  # Hope format doesn't change

# vs boto3 approach
try:
    response = client.create_session(agentId=agent_id)
except client.exceptions.ThrottlingException:
    # Explicit exception type
    backoff_and_retry()
except ClientError as e:
    if e.response['Error']['Code'] == 'ValidationException':
        # Handle validation error
```

**Verdict: Use boto3 directly**

## 5. Similar Projects in Other Clouds

### Google Cloud Shell (covered above)

**CLI Access:** No direct CLI wrapper found. Primary access is web-based.

**gcloud CLI:** Provides `gcloud alpha cloud-shell ssh` for SSH access to Cloud Shell VM, but this requires existing Cloud Shell session via web.

**Takeaway:** Google prioritizes web-based access over CLI wrappers.

### Azure Cloud Shell (covered above)

**CLI Access:** No standalone CLI wrapper found.

**Azure CLI:** Provides commands for managing Azure resources, but Cloud Shell itself is web/browser-based.

**Azure Cloud Shell integration:** The Azure CLI documentation embeds Cloud Shell (try-it button), but no reverse integration (CLI-to-Cloud-Shell wrapper).

**Takeaway:** Azure also prioritizes web-based access.

### Anthropic Claude Code Interpreter (LOW confidence)

**Status:** Claude (via claude.ai web interface) has code execution capabilities.

**CLI Access:** No official CLI wrapper found.

**API Access:** Anthropic API doesn't expose separate Code Interpreter API; it's integrated into Claude's tool use system.

**Takeaway:** Code execution is model-integrated, not a standalone service like AWS AgentCore.

## 6. CLI Framework Recommendations

### Click (HIGH confidence - RECOMMENDED for CLI structure)

**Website:** https://click.palletsprojects.com/
**PyPI:** https://pypi.org/project/click/

**Features:**
- Decorator-based command definition
- Automatic help generation
- Arbitrary nesting of commands
- Built-in interactive prompts: `@click.option('--name', prompt='Your name')`
- Lazy loading of subcommands
- Parameter validation

**Example:**
```python
import click

@click.command()
@click.option('--count', default=1, help='Number of greetings.')
@click.option('--name', prompt='Your name', help='The person to greet.')
def hello(count, name):
    """Simple program that greets NAME for a total of COUNT times."""
    for _ in range(count):
        click.echo(f'Hello, {name}!')

if __name__ == '__main__':
    hello()
```

**Use in our project:**
- Command structure: `ci-shell [OPTIONS]`
- Subcommands if needed: `ci-shell session list`, `ci-shell session start`
- Interactive prompts for configuration

### python-prompt-toolkit (HIGH confidence - RECOMMENDED for REPL)

**GitHub:** https://github.com/prompt-toolkit/python-prompt-toolkit
**PyPI:** https://pypi.org/project/prompt-toolkit/

**Features:**
- Advanced interactive CLI applications
- Syntax highlighting while typing (via Pygments)
- Multi-line input editing
- Code completion
- Emacs and Vi keybindings
- Reverse/forward incremental search
- Auto-suggestions (fish shell style)
- Unicode/double-width character support
- Mouse support
- Multiple input buffers
- No global state (multiple instances in same process)

**Dependencies:** Only Pygments and wcwidth

**Cross-platform:** Linux, macOS, FreeBSD, OpenBSD, Windows

**Use in our project:**
- Interactive REPL for code input
- Syntax highlighting for Python code
- Command history (persistent across sessions)
- Tab completion for imports/variables
- Multi-line editing for complex code

**Alternative:** Python's built-in `cmd` module (much simpler, fewer features)

### IPython (MEDIUM confidence - reference for patterns)

**GitHub:** https://github.com/ipython/ipython
**PyPI:** https://pypi.org/project/ipython/

**What it is:** Enhanced interactive Python shell

**Key Patterns:**
- Object introspection (? and ??)
- Persistent input history
- Output caching with automatic references
- Extensible tab completion
- Magic commands (%time, %run, %debug, etc.)
- Shell access (!ls, !git status)
- Session logging and reloading
- Embedded debugging (pdb integration)

**Relevance:**
- **Don't embed IPython** - Too heavyweight, opinionated
- **Do learn from patterns**: History management, output caching, introspection
- **Consider**: Expose Code Interpreter session as "remote IPython kernel" concept

**Architecture Lesson:** IPython is modular, configuration-driven, extensible via plugins. We should follow similar principles.

## 7. AWS AgentCore Code Interpreter APIs

### Available APIs (MEDIUM confidence)

**Source:** https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-getting-started.html

**IAM Actions:**
```
bedrock-agentcore:CreateCodeInterpreter
bedrock-agentcore:StartCodeInterpreterSession
bedrock-agentcore:InvokeCodeInterpreter
bedrock-agentcore:StopCodeInterpreterSession
bedrock-agentcore:DeleteCodeInterpreter
bedrock-agentcore:ListCodeInterpreters
bedrock-agentcore:GetCodeInterpreter
bedrock-agentcore:GetCodeInterpreterSession
bedrock-agentcore:ListCodeInterpreterSessions
```

**Usage Approaches:**
1. **Via AWS Strands** (high-level framework) - Abstracts session management, conversation handling
2. **Direct usage** (SDK/boto3) - More control over sessions

**boto3 client:** `bedrock-agent-runtime`

**Available methods (session management):**
- `create_session()` - Create new session
- `get_session()` - Retrieve session details
- `update_session()` - Update existing session
- `delete_session()` - Delete session
- `list_sessions()` - List all sessions (paginated)
- `end_session()` - End active session

**Available methods (invocation):**
- `create_invocation()` - Create invocation
- `put_invocation_step()` - Add step to invocation
- `get_invocation_step()` - Retrieve invocation step details
- `list_invocation_steps()` - List invocation steps (paginated)
- `list_invocations()` - List invocations (paginated)

**Note:** The exact API signatures for Code Interpreter operations were not found in public documentation. The bedrock-agent-runtime APIs above are general agent APIs. Code Interpreter may use a different client or service name.

**Research Gap:** Need to investigate actual boto3 API for Code Interpreter. Possibilities:
1. Separate boto3 client (e.g., `bedrock-agentcore`, `bedrock-code-interpreter`)
2. Part of bedrock-agent-runtime with specific parameters
3. Uses generic invocation APIs with Code Interpreter "tool" specification

**Action Item:** Phase-specific research needed to determine exact boto3 API surface.

### bedrock-agentcore Python SDK (MEDIUM confidence)

**PyPI:** https://pypi.org/project/bedrock-agentcore/
**GitHub:** https://github.com/aws/bedrock-agentcore-sdk-python
**Version:** 1.0.7 (as of research date)
**Python:** >=3.10

**Purpose:** SDK for deploying agents to AWS Bedrock AgentCore (managed infrastructure)

**Pattern:**
```python
from bedrock_agentcore import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

@app.entrypoint
def production_agent(request):
    return my_local_agent(request.get("prompt"))

app.run()
```

**Services mentioned:**
- Code Interpreter: "Secure sandboxed execution"
- Memory: Conversation history
- Gateway: Tool access
- Identity: Authentication

**Investigation:** Local installation found at `/opt/homebrew/lib/python3.11/site-packages/bedrock_agentcore/`

**Structure:**
```
bedrock_agentcore/
├── __init__.py
├── runtime/          # BedrockAgentCoreApp, RequestContext
├── memory/           # Conversation history
├── services/         # identity.py only (no code_interpreter.py)
├── tools/            # Tool framework
├── identity/         # Authentication
└── _utils/           # Internal utilities
```

**Key Finding:** The official AWS SDK does NOT include Code Interpreter client code in `services/`. Only `identity.py` exists.

**Implication:** Code Interpreter APIs are likely accessed via:
1. Standard boto3 `bedrock-agent-runtime` client, OR
2. Separate boto3 client (not yet discovered), OR
3. Internal to bedrock-agentcore runtime (not exposed as standalone)

**Verdict:** bedrock-agentcore is for deploying agents TO AgentCore, not for USING AgentCore services directly. We need underlying boto3 APIs.

## Recommendations

### Primary Technology Stack

| Component | Recommendation | Rationale |
|-----------|---------------|-----------|
| **AWS API Access** | boto3 (bedrock-agent-runtime client) | Stable, native Python exceptions, testable, configurable |
| **CLI Framework** | Click | Decorator-based, automatic help, interactive prompts |
| **REPL Engine** | python-prompt-toolkit | Syntax highlighting, history, completion, multi-line editing |
| **Configuration** | Click config + botocore.config.Config | Click for CLI args/prompts, botocore for AWS client config |
| **Session Management** | boto3 session APIs | create_session, invoke, end_session pattern |

### Architecture Pattern (SSM-inspired)

```
User Terminal
    ↓ stdin (Python code)
ci-shell (prompt-toolkit REPL)
    ↓ boto3.client('bedrock-agent-runtime')
AWS AgentCore Code Interpreter
    ↓ code execution in sandbox
Results streamed back to REPL
```

### Implementation Phases

**Phase 1: Session Management**
- Implement: create_session, list_sessions, get_session, end_session
- Use: boto3 with bedrock-agent-runtime client
- Pattern: SSM Session Manager lifecycle

**Phase 2: Code Execution**
- Implement: Send code to interpreter, receive results
- Use: invoke/invocation APIs (TBD based on actual API)
- Pattern: Docker exec (stdin/stdout streaming)

**Phase 3: Interactive REPL**
- Implement: prompt-toolkit REPL with syntax highlighting
- Use: Click for CLI entry, prompt-toolkit for REPL loop
- Pattern: IPython (history, multi-line, completion)

**Phase 4: File Operations**
- Implement: Upload files to session, download results
- Use: boto3 S3 integration or AgentCore file APIs
- Pattern: MCP server file operations

### Open Questions for Phase-Specific Research

1. **Exact boto3 API for Code Interpreter**: Which client? Which methods? What are parameters?
2. **Streaming vs polling**: Does invoke return immediately or stream results?
3. **File I/O**: How are files uploaded to/downloaded from sandbox?
4. **Session persistence**: How long do sessions last? Can they be resumed?
5. **Environment customization**: Can we install packages in sandbox? Persist environment?
6. **Output formats**: How are print statements, return values, exceptions represented in response?

## Sources

| Source | Type | Confidence | URL |
|--------|------|------------|-----|
| code-interpreter-mcp-server | GitHub | HIGH | https://github.com/jariy17/code-interpreter-mcp-server |
| AWS AgentCore SDK (Python) | GitHub | HIGH | https://github.com/aws/bedrock-agentcore-sdk-python |
| AgentCore Fullstack Template | GitHub | MEDIUM | https://github.com/awslabs/fullstack-solution-template-for-agentcore |
| AWS SSM Session Manager | Official Docs | HIGH | https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html |
| boto3 | PyPI | HIGH | https://pypi.org/project/boto3/ |
| botocore Config | Official Docs | HIGH | https://docs.aws.amazon.com/botocore/latest/reference/config.html |
| AWS CLI Repository | GitHub | MEDIUM | https://github.com/aws/aws-cli |
| AWS CLI Configure | GitHub Source | HIGH | https://github.com/aws/aws-cli/blob/v2/awscli/customizations/configure/configure.py |
| Click | Official Site | HIGH | https://click.palletsprojects.com/ |
| python-prompt-toolkit | GitHub | HIGH | https://github.com/prompt-toolkit/python-prompt-toolkit |
| IPython | GitHub | HIGH | https://github.com/ipython/ipython |
| Docker Engine API | Official Docs | LOW | https://docs.docker.com/engine/api/ (content unavailable) |
| Google Cloud Shell | Official Docs | MEDIUM | https://docs.cloud.google.com/shell/docs/how-cloud-shell-works |
| Azure Cloud Shell | Official Docs | MEDIUM | https://learn.microsoft.com/en-us/azure/cloud-shell/overview |
| AgentCore Code Interpreter Getting Started | Official Docs | MEDIUM | https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-interpreter-getting-started.html |
| bedrock-agent-runtime boto3 | Official Docs | MEDIUM | https://docs.aws.amazon.com/boto3/latest/reference/services/bedrock-agent-runtime.html |

## Confidence Assessment

| Area | Confidence | Reason |
|------|-----------|--------|
| Existing wrappers | HIGH | Found one direct precedent (MCP server) with source code |
| Similar patterns (SSM) | HIGH | Official AWS documentation, proven architecture |
| boto3 vs CLI | HIGH | Direct experience + official documentation |
| CLI frameworks | HIGH | Mature libraries with extensive documentation |
| AgentCore APIs | LOW | Official docs lack boto3 examples; API surface unclear |
| Other cloud CLIs | MEDIUM | Official docs but no CLI wrappers found |

## Critical Gaps

1. **Exact boto3 Code Interpreter API**: Research found IAM actions but not boto3 client methods
   - **Mitigation**: Phase 1 research must reverse-engineer from MCP server or find internal AWS docs
   - **Risk**: Medium - may require experimentation or AWS support engagement

2. **Streaming vs polling model**: Unknown how code execution results are returned
   - **Mitigation**: Phase 2 research with actual API testing
   - **Risk**: Low - either model is implementable

3. **Session storage/file I/O**: Unclear how files are managed in sandbox
   - **Mitigation**: Phase 4 research + refer to MCP server implementation
   - **Risk**: Low - workarounds exist (base64 encoding if needed)

## Next Steps

1. **Immediate**: Investigate actual boto3 client for Code Interpreter
   - Try: `boto3.client('bedrock-agentcore')`
   - Try: Examine MCP server's `bedrock-agentcore` npm package to infer API
   - Try: AWS support or Bedrock team contact

2. **Phase 0 (Prototype)**: Minimal viable session test
   - Goal: Create session, execute "print('hello')", retrieve output, end session
   - Confirm: boto3 API surface, authentication requirements, response format

3. **Phase 1 (Alpha)**: Basic REPL with session management
   - Implement: Click CLI + basic REPL loop
   - Connect: boto3 session APIs
   - Test: Multi-statement execution, error handling

4. **Phase 2 (Beta)**: Enhanced REPL with prompt-toolkit
   - Implement: Syntax highlighting, history, completion
   - Polish: Error messages, session recovery, configuration

5. **Phase 3 (Production)**: File I/O and persistence
   - Implement: File upload/download
   - Add: Session listing, resumption
   - Document: Usage patterns, best practices
