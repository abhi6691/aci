# AWS AgentCore Code Interpreter API Surface Research

**Domain:** AWS Bedrock Agent Runtime with Code Interpretation
**Researched:** 2026-02-19
**Overall Confidence:** MEDIUM

## Executive Summary

AWS Bedrock Code Interpreter is implemented as a **parent action group signature** (`AMAZON.CodeInterpreter`) within the Bedrock Agent Runtime API. It provides a sandboxed Python execution environment accessible through agent invocation rather than direct API calls. The API surface consists of:

1. **Session Management**: Create/manage sessions via standard Bedrock agent session APIs
2. **Invocation**: Code execution happens through `InvokeAgent` or `InvokeInlineAgent` APIs with code interpreter enabled
3. **Trace Information**: Detailed execution logs including inputs, outputs, errors, and file operations
4. **File Operations**: Support for both input files (S3/byte content) and output files (generated artifacts)
5. **Streaming Responses**: Event-based streaming with separate events for output, files, and traces

**Key Finding**: There is NO direct `invoke-code-interpreter` CLI command. Code execution happens through agent invocation with the code interpreter action group enabled.

## 1. Session Lifecycle APIs

### Session Management Commands

| CLI Command | Purpose | Key Parameters |
|-------------|---------|---------------|
| `create-session` | Create new session | `--session-identifier` (optional), timeout config |
| `get-session` | Retrieve session details | `--session-identifier` (required) |
| `update-session` | Modify session configuration | `--session-identifier`, session state |
| `delete-session` | Delete session | `--session-identifier` |
| `end-session` | Gracefully end session | `--session-identifier` |
| `list-sessions` | List all sessions | Pagination support |

### Session State Management

**Session Persistence:**
- Sessions persist until `idleSessionTTLInSeconds` expires (default: 60-3600 seconds)
- Use same `sessionId` across requests to maintain conversation state
- Session identifier: 2-100 characters, pattern: `[0-9a-zA-Z._:-]+`

**Session State Components:**

```python
sessionState = {
    'sessionAttributes': {
        'key': 'value'  # Persists entire session
    },
    'promptSessionAttributes': {
        'key': 'value'  # Persists single turn only
    },
    'conversationHistory': {
        'messages': [
            {
                'role': 'user' | 'assistant',
                'content': [{'text': 'string'}]
            }
        ]
    },
    'files': [
        {
            'name': 'string',
            'source': {
                'sourceType': 'S3' | 'BYTE_CONTENT',
                's3Location': {'uri': 's3://bucket/key'},
                'byteContent': {
                    'data': b'base64-encoded-bytes',
                    'mediaType': 'application/pdf'
                }
            },
            'useCase': 'CODE_INTERPRETER' | 'CHAT'
        }
    ],
    'knowledgeBaseConfigurations': [...],
    'returnControlInvocationResults': [...]
}
```

**Important Notes:**
- Maximum 5 files per session
- Maximum 10 MB total file size
- Maximum 25 concurrent active code interpretation sessions per AWS account
- If `returnControlInvocationResults` is included, `inputText` is ignored

### SDK Methods (Boto3)

```python
import boto3

client = boto3.client('bedrock-agent-runtime')

# Create session
response = client.create_session(
    sessionId='my-session-id',
    idleSessionTTLInSeconds=3600
)

# Get session
response = client.get_session(
    sessionId='my-session-id'
)

# Update session
response = client.update_session(
    sessionId='my-session-id',
    sessionState={...}
)

# End session
response = client.end_session(
    sessionId='my-session-id'
)
```

## 2. Code Interpreter Invocation

### No Direct Invocation API

**Key Finding:** Code Interpreter is NOT invoked directly. Instead:
1. Create an agent with `AMAZON.CodeInterpreter` parent action group signature
2. Use standard `invoke_agent()` or `invoke_inline_agent()` APIs
3. Agent orchestration layer decides when to execute code based on user prompts

### Agent Invocation APIs

**Primary Methods:**
- `invoke_agent()` - Invoke pre-configured agent
- `invoke_inline_agent()` - Invoke agent with inline configuration

### invoke_agent() Method

```python
response = client.invoke_agent(
    agentId='string',           # Required
    agentAliasId='string',      # Required
    sessionId='string',         # Required
    inputText='string',         # User prompt
    enableTrace=True,           # Enable reasoning trace
    endSession=False,           # End session flag
    memoryId='string',          # Memory identifier
    sessionState={              # Session context
        'files': [...],         # Input files for code interpreter
        'sessionAttributes': {...},
        'conversationHistory': {...}
    },
    bedrockModelConfigurations={
        'performanceConfig': {
            'latency': 'standard' | 'optimized'
        }
    },
    streamingConfigurations={
        'applyGuardrailInterval': 123,
        'streamFinalResponse': True
    }
)
```

### invoke_inline_agent() Method

```python
response = client.invoke_inline_agent(
    sessionId='string',         # Required
    foundationModel='string',   # Required: e.g., 'claude-3-5-sonnet-v2'
    instruction='string',       # Required: min 40 chars
    inputText='string',         # User prompt
    actionGroups=[
        {
            'actionGroupName': 'CodeInterpreter',
            'parentActionGroupSignature': 'AMAZON.CodeInterpreter',
            # No executor, apiSchema, or description needed
        }
    ],
    inlineSessionState={
        'files': [...],         # Input files
        'sessionAttributes': {...}
    },
    enableTrace=True,
    idleSessionTTLInSeconds=3600
)
```

### Parent Action Group Signatures

| Signature | Purpose |
|-----------|---------|
| `AMAZON.UserInput` | Request additional information from user |
| `AMAZON.CodeInterpreter` | Execute code to complete tasks |
| `ANTHROPIC.Computer` | Use computer tools (Claude 3.5 Sonnet v2+) |
| `ANTHROPIC.Bash` | Execute bash commands |
| `ANTHROPIC.TextEditor` | Text editor functionality |

## 3. Code Interpreter Tools

### Available Tools (INFERRED)

Based on trace structure and invocation patterns, Code Interpreter provides:

**Confirmed Tools:**
- **Code Execution**: Execute Python code in sandboxed environment
- **File Operations**: Read/write files during execution

**Structure from Traces:**

```json
{
    "invocationType": "ACTION_GROUP_CODE_INTERPRETER",
    "codeInterpreterInvocationInput": {
        "code": "string",           // Python code to execute
        "files": ["string"]         // File references to use
    }
}
```

**Note:** Unlike Anthropic's native Code Interpreter (which exposes `executeCommand`, `readFile`, `writeFile` as distinct tools), AWS Bedrock's implementation appears to abstract these into the agent orchestration layer. The agent decides what code to generate and execute based on user intent.

### Tool Discovery Limitations

**Confidence: LOW**

The documentation does NOT explicitly enumerate individual tools like:
- `executeCommand`
- `readFile`
- `writeFile`
- `installPackage`

These may be:
1. Abstracted into the code generation layer (agent writes Python code to read files, install packages, etc.)
2. Not exposed as discrete tool choices
3. Handled implicitly by the sandbox environment

**Recommendation:** Needs deeper research through:
- AWS SDK source code inspection
- Agent trace analysis with code interpreter enabled
- Community examples/blog posts

## 4. Request/Response Formats

### Request Format

**Via invoke_agent():**

```python
request = {
    'agentId': 'AGENT123',
    'agentAliasId': 'ALIAS456',
    'sessionId': 'session-789',
    'inputText': 'Calculate the square root of 2 to 10 decimal places',
    'enableTrace': True,
    'sessionState': {
        'files': [
            {
                'name': 'data.csv',
                'source': {
                    'sourceType': 'BYTE_CONTENT',
                    'byteContent': {
                        'data': b'base64_encoded_csv_data',
                        'mediaType': 'text/csv'
                    }
                },
                'useCase': 'CODE_INTERPRETER'
            }
        ]
    }
}
```

### Response Format (Event Stream)

**Response Structure:**

The API returns an **EventStream** with multiple event types:

```python
response = {
    'completion': EventStream([
        # Event 1: Trace (reasoning/orchestration)
        {
            'trace': {
                'agentId': 'string',
                'sessionId': 'string',
                'trace': {
                    'orchestrationTrace': {
                        'invocationInput': {
                            'invocationType': 'ACTION_GROUP_CODE_INTERPRETER',
                            'codeInterpreterInvocationInput': {
                                'code': 'import math\nmath.sqrt(2)',
                                'files': []
                            },
                            'traceId': 'trace-123'
                        },
                        'observation': {
                            'type': 'ACTION_GROUP',
                            'codeInterpreterInvocationOutput': {
                                'executionOutput': '1.4142135623730951',
                                'executionError': None,
                                'executionTimeout': False,
                                'files': [],
                                'metadata': {
                                    'usage': {
                                        'inputTokens': 50,
                                        'outputTokens': 10
                                    }
                                }
                            },
                            'traceId': 'trace-123'
                        },
                        'modelInvocationInput': {
                            'text': 'User wants square root of 2',
                            'type': 'ORCHESTRATION',
                            'inferenceConfiguration': {...}
                        }
                    }
                }
            }
        },
        # Event 2: Files (if code generated files)
        {
            'files': {
                'files': [
                    {
                        'name': 'output.png',
                        'type': 'image/png',
                        'bytes': b'base64_encoded_image'
                    }
                ]
            }
        },
        # Event 3: Final Response Chunk
        {
            'chunk': {
                'bytes': b'The square root of 2 is approximately 1.414',
                'attribution': {
                    'citations': [...]
                }
            }
        }
    ])
}
```

### Event Types in ResponseStream

| Event Type | Purpose | Key Fields |
|------------|---------|------------|
| `trace` | Agent reasoning/execution details | `agentId`, `sessionId`, `trace` (orchestration/pre/post) |
| `chunk` | Agent response text with citations | `bytes`, `attribution.citations` |
| `files` | Code interpreter file outputs | `files[]` (name, type, bytes) |
| `returnControl` | Action group control return | `invocationId`, `invocationInputs` |
| Exceptions | Error events | `accessDeniedException`, `throttlingException`, etc. |

### Output Structure Details

**CodeInterpreterInvocationOutput:**

```json
{
    "executionOutput": "string",        // Successful output (stdout)
    "executionError": "string",         // Error message if failed
    "executionTimeout": false,          // Timeout flag
    "files": ["file1.txt"],            // Generated files
    "metadata": {
        "usage": {
            "inputTokens": 123,
            "outputTokens": 456
        }
    }
}
```

**Important Notes:**
- `executionOutput` contains stdout/successful results
- `executionError` contains error messages (no explicit stderr field)
- No explicit exit code field documented
- Execution time not explicitly returned (trace has timestamp)

## 5. File Operations

### Input Files

**Two Methods:**

1. **Inline Byte Content:**
```python
file = {
    'name': 'data.csv',
    'source': {
        'sourceType': 'BYTE_CONTENT',
        'byteContent': {
            'data': b'base64_encoded_data',  # Max 10MB
            'mediaType': 'text/csv'
        }
    },
    'useCase': 'CODE_INTERPRETER'
}
```

2. **S3 Location:**
```python
file = {
    'name': 'large-dataset.csv',
    'source': {
        'sourceType': 'S3',
        's3Location': {
            'uri': 's3://my-bucket/path/to/file.csv'
        }
    },
    'useCase': 'CODE_INTERPRETER'
}
```

**Constraints:**
- **Max files per session:** 5
- **Max total size:** 10 MB
- **Individual file limit (byte content):** 10 MB (10,485,760 bytes)
- **Encoding:** Base64 for binary data
- **S3 URI pattern:** `s3://[bucket-name]/[object-path]`

**Supported Input File Types:**
CSV, XLS, XLSX, YAML, JSON, DOC, DOCX, HTML, MD, TXT, PDF

### Output Files

**Returned in FilePart event:**

```python
{
    'files': {
        'files': [
            {
                'name': 'output.png',
                'type': 'image/png',
                'bytes': b'base64_encoded_image'  # Max 1MB per file
            }
        ]
    }
}
```

**Constraints:**
- **Max output files:** 5 files per response
- **Max file size:** 1 MB (1,000,000 bytes) per file
- **Encoding:** Base64-encoded binary data
- **Metadata:** File name and MIME type included

**Supported Output File Types:**
CSV, XLS, XLSX, YAML, JSON, DOC, DOCX, HTML, MD, TXT, PDF, PNG

### File Access in Code

**How code accesses files (INFERRED):**

When files are provided in `sessionState.files`, they likely:
1. Are made available in the sandbox filesystem
2. Can be accessed by path (e.g., `/tmp/data.csv`)
3. Are referenced by the `files` array in `codeInterpreterInvocationInput`

**Confidence: LOW** - Exact file access patterns not documented. Needs validation through trace analysis.

## 6. Error Handling

### API-Level Exceptions

| Exception | HTTP Status | Description | Retry Strategy |
|-----------|------------|-------------|----------------|
| `AccessDeniedException` | 403 | Missing permissions | Check IAM policies, don't retry |
| `ValidationException` | 400 | Invalid request parameters | Fix request, don't retry |
| `ResourceNotFoundException` | 404 | Agent/session not found | Verify identifiers, don't retry |
| `ConflictException` | 409 | Operation conflict | Resolve conflict, retry |
| `ThrottlingException` | 429 | Rate limit exceeded | Exponential backoff, retry |
| `ServiceQuotaExceededException` | 400 | Quota exceeded | Wait or request increase |
| `BadGatewayException` | 502 | Dependency server issue | Retry with backoff |
| `DependencyFailedException` | 424 | Resource configuration issue | Check dependencies |
| `ModelNotReadyException` | 424 | Model not ready | SDK auto-retries up to 5 times |
| `InternalServerException` | 500 | Internal error | Retry with backoff |

### Code Execution Errors

**In CodeInterpreterInvocationOutput:**

```json
{
    "executionError": "ZeroDivisionError: division by zero",
    "executionTimeout": false
}
```

**Error Types:**
- **Execution errors:** Runtime exceptions in Python code
- **Timeout errors:** `executionTimeout: true` flag
- **File errors:** (Implicitly in executionError message)

**No Explicit Fields For:**
- Exit codes
- Signal codes
- stderr (separate from executionError)
- Stack traces (may be in executionError string)

### Rate Limits & Quotas

**Documented Limits:**
- **Concurrent sessions:** 25 per AWS account
- **File size:** 10 MB total per session
- **Output file size:** 1 MB per file

**Undocumented:**
- Requests per second
- Tokens per minute
- Execution time limits (timeout behavior documented but not threshold)

**Confidence: LOW** - Rate limits not explicitly documented in API reference.

### Timeout Behavior

- `executionTimeout` boolean flag indicates timeout
- No documented default timeout value
- Configurable via agent settings (likely)

## 7. Trace Information

### Enabling Traces

```python
response = client.invoke_agent(
    enableTrace=True,  # Enable detailed trace
    ...
)
```

### Trace Event Structure

```json
{
    "trace": {
        "agentId": "AGENT123",
        "agentName": "MyAgent",
        "agentAliasId": "ALIAS456",
        "sessionId": "session-789",
        "agentVersion": "1",
        "trace": {
            "orchestrationTrace": {...},
            "preProcessingTrace": {...},
            "postProcessingTrace": {...},
            "customOrchestrationTrace": {...},
            "failureTrace": {...},
            "guardrailTrace": {...},
            "routingClassifierTrace": {...}
        },
        "callerChain": [
            {"agentAliasArn": "arn:aws:..."}
        ]
    }
}
```

### OrchestrationTrace Details

**For Code Interpreter invocations:**

```json
{
    "orchestrationTrace": {
        "modelInvocationInput": {
            "traceId": "trace-123",
            "text": "User request",
            "type": "ORCHESTRATION",
            "foundationModel": "claude-3-5-sonnet-v2",
            "inferenceConfiguration": {
                "maximumLength": 2048,
                "temperature": 0.7,
                "topP": 0.9,
                "topK": 250,
                "stopSequences": []
            },
            "promptCreationMode": "DEFAULT",
            "parserMode": "DEFAULT"
        },
        "invocationInput": {
            "invocationType": "ACTION_GROUP_CODE_INTERPRETER",
            "codeInterpreterInvocationInput": {
                "code": "import math\nresult = math.sqrt(2)\nprint(result)",
                "files": []
            },
            "traceId": "trace-123"
        },
        "observation": {
            "type": "ACTION_GROUP",
            "codeInterpreterInvocationOutput": {
                "executionOutput": "1.4142135623730951\n",
                "executionError": null,
                "executionTimeout": false,
                "files": [],
                "metadata": {
                    "usage": {
                        "inputTokens": 45,
                        "outputTokens": 12
                    },
                    "rawResponse": {...}
                }
            },
            "traceId": "trace-123"
        },
        "rationale": {
            "traceId": "trace-123",
            "text": "The user wants to calculate the square root of 2. I will use Python's math library to compute this."
        }
    }
}
```

### Trace Use Cases

1. **Debugging:** See exact code executed and results
2. **Monitoring:** Track token usage per invocation
3. **Auditing:** Log all inputs/outputs for compliance
4. **Optimization:** Identify slow/failing invocations
5. **Understanding:** View agent reasoning process

## 8. Region Availability

**Supported Regions:**
- US East (N. Virginia) - `us-east-1`
- US West (Oregon) - `us-west-2`
- Europe (Frankfurt) - `eu-central-1`

**Important:** Code Interpreter availability is region-specific. Verify support before deploying.

## 9. Invocation Management APIs

### Background Invocation Pattern

AWS provides granular invocation tracking:

```bash
# Create invocation
aws bedrock-agent-runtime create-invocation \
  --session-identifier session-123 \
  --description "Calculate quarterly revenue" \
  --invocation-id inv-456

# Add invocation steps
aws bedrock-agent-runtime put-invocation-step \
  --session-identifier session-123 \
  --invocation-identifier inv-456 \
  --invocation-step-id step-1 \
  --invocation-step-time 2026-02-19T10:30:00Z \
  --payload file://step-payload.json

# Get step details
aws bedrock-agent-runtime get-invocation-step \
  --session-identifier session-123 \
  --invocation-identifier inv-456 \
  --invocation-step-id step-1

# List invocations
aws bedrock-agent-runtime list-invocations \
  --session-identifier session-123
```

**Invocation Step Payload:**

```json
{
    "contentBlocks": [
        {
            "text": "Step output text"
        },
        {
            "image": {
                "format": "png",
                "source": {
                    "bytes": "base64_image_data"
                }
            }
        }
    ]
}
```

**Use Case:** Store conversation checkpoints including text and images for:
- Session replay
- Audit trails
- Fine-tuning data collection

## 10. SDK Examples

### Python (Boto3)

```python
import boto3
import json
import base64

client = boto3.client('bedrock-agent-runtime', region_name='us-west-2')

# Prepare input file
with open('data.csv', 'rb') as f:
    file_bytes = f.read()

# Invoke agent with code interpreter
response = client.invoke_agent(
    agentId='AGENT123',
    agentAliasId='ALIAS456',
    sessionId='my-session',
    inputText='Analyze this CSV and plot revenue trends',
    enableTrace=True,
    sessionState={
        'files': [
            {
                'name': 'data.csv',
                'source': {
                    'sourceType': 'BYTE_CONTENT',
                    'byteContent': {
                        'data': file_bytes,
                        'mediaType': 'text/csv'
                    }
                },
                'useCase': 'CODE_INTERPRETER'
            }
        ]
    }
)

# Process event stream
event_stream = response['completion']
for event in event_stream:
    if 'chunk' in event:
        print(event['chunk']['bytes'].decode('utf-8'))
    elif 'trace' in event:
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
        for file in event['files']['files']:
            print(f"Generated file: {file['name']}")
            with open(file['name'], 'wb') as f:
                f.write(file['bytes'])
```

### Inline Agent Example

```python
response = client.invoke_inline_agent(
    sessionId='inline-session',
    foundationModel='anthropic.claude-3-5-sonnet-20241022-v2:0',
    instruction='You are a data analyst assistant. Help users analyze data.',
    inputText='Calculate the mean of [1, 2, 3, 4, 5]',
    actionGroups=[
        {
            'actionGroupName': 'CodeInterpreter',
            'parentActionGroupSignature': 'AMAZON.CodeInterpreter'
        }
    ],
    enableTrace=True,
    idleSessionTTLInSeconds=1800
)

# Process response stream
for event in response['completion']:
    if 'chunk' in event:
        print(event['chunk']['bytes'].decode('utf-8'))
```

## 11. Key Gaps & Uncertainties

### HIGH Priority Gaps

1. **Tool Enumeration:** Exact list of available code interpreter tools (executeCommand, readFile, etc.)
   - **Confidence: LOW**
   - **Mitigation:** Inspect agent traces with code interpreter enabled

2. **File Path Resolution:** How uploaded files are referenced in code
   - **Confidence: LOW**
   - **Mitigation:** Test with file uploads and examine generated code

3. **Rate Limits:** Specific requests/sec, tokens/minute limits
   - **Confidence: LOW**
   - **Mitigation:** Check AWS Service Quotas console

4. **Execution Timeout:** Default and max timeout values
   - **Confidence: LOW**
   - **Mitigation:** Test long-running code, check agent configuration

5. **Exit Codes:** Whether exit codes are returned separate from errors
   - **Confidence: MEDIUM**
   - **Mitigation:** Test failing code, check executionError field

### MEDIUM Priority Gaps

6. **Package Installation:** Can code install packages at runtime? (pip install)
   - **Confidence: LOW**
   - **Mitigation:** Test with package import, check available packages

7. **Stdout/Stderr Separation:** Whether stderr is separate from executionError
   - **Confidence: MEDIUM**
   - **Mitigation:** Test code with print() and stderr writes

8. **Environment Variables:** Available environment variables in sandbox
   - **Confidence: LOW**
   - **Mitigation:** Execute `os.environ` and check output

9. **Networking:** Whether outbound network requests are allowed
   - **Confidence: LOW**
   - **Mitigation:** Test with requests library

10. **Persistent Storage:** Whether files persist across invocations in same session
    - **Confidence: MEDIUM**
    - **Mitigation:** Test file write then read in subsequent invocation

## 12. Comparison to Anthropic Native Code Interpreter

| Feature | AWS Bedrock | Anthropic Native |
|---------|-------------|------------------|
| **Invocation** | Via agent orchestration | Direct tool calls |
| **Tool Visibility** | Abstracted (LOW confidence) | Explicit tools listed |
| **File Input** | S3 or byte content | Base64 encoded |
| **File Output** | Event stream, separate files event | Tool result block |
| **Session Management** | Built-in session APIs | Conversation-based |
| **Trace Detail** | Comprehensive orchestration trace | Tool use blocks |
| **Region Restrictions** | 3 regions | Global |
| **Concurrency Limits** | 25 sessions/account | Per-tier API limits |

## 13. Sources

**HIGH Confidence Sources:**
- AWS Bedrock Agent Runtime API Reference: https://docs.aws.amazon.com/bedrock/latest/APIReference/
- SessionState: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_SessionState.html
- InvokeAgent: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeAgent.html
- InvokeInlineAgent: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeInlineAgent.html
- CodeInterpreterInvocationOutput: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_CodeInterpreterInvocationOutput.html
- ResponseStream: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_ResponseStream.html

**MEDIUM Confidence Sources:**
- Bedrock User Guide - Code Interpretation: https://docs.aws.amazon.com/bedrock/latest/userguide/agents-code-interpretation.html
- Trace Events: https://docs.aws.amazon.com/bedrock/latest/userguide/trace-events.html
- Session State Management: https://docs.aws.amazon.com/bedrock/latest/userguide/agents-session-state.html

**Tool Discovery - LOW Confidence:**
- No official documentation found enumerating individual code interpreter tools
- Tool structure inferred from trace event schemas

## 14. Recommendations for ci-shell

### Architecture Implications

1. **Session Management:**
   - Wrap `create_session`, `get_session`, `end_session` in user-friendly commands
   - Track session state locally (map user-friendly IDs to AWS session IDs)
   - Implement auto-cleanup of idle sessions

2. **File Operations:**
   - Support both local file upload (convert to byte content) and S3 references
   - Handle base64 encoding/decoding transparently
   - Validate file size before upload (10MB total limit)
   - Stream large files to S3 instead of inline upload

3. **Response Processing:**
   - Parse event stream and separate:
     - Agent response text (chunk events)
     - Execution output (trace events)
     - Generated files (files events)
     - Errors (exception events)
   - Optionally suppress or show traces based on verbosity flag

4. **Error Handling:**
   - Distinguish between API errors (HTTP exceptions) and execution errors (code failures)
   - Implement exponential backoff for throttling/timeout errors
   - Surface execution errors with clear formatting

5. **Tool Abstraction:**
   - Since tools aren't explicitly enumerated, focus on prompting patterns:
     - "Execute this Python code: ..."
     - "Read file data.csv and show first 5 rows"
     - "Install package X and import it"
   - Let agent orchestration handle tool selection

### Feature Prioritization

**Phase 1 (MVP):**
- Session create/list/delete
- Simple code execution via natural language prompts
- Display execution output and errors
- Basic file input (local files)

**Phase 2:**
- File output handling (download generated files)
- Trace display (optional, for debugging)
- S3 file input support
- Session state persistence

**Phase 3:**
- Multi-turn conversations with context
- Inline agent mode (no pre-created agent required)
- Advanced error recovery
- Performance optimization (parallel invocations)

### Phase-Specific Research Needs

**Phase 1:** No additional research needed. Current findings sufficient.

**Phase 2:**
- Research file path resolution (how files are accessed in code)
- Test package installation capabilities
- Validate execution timeout behavior

**Phase 3:**
- Deep dive into agent collaboration (multi-agent patterns)
- Investigate custom orchestration (Lambda-based control)
- Explore guardrail integration for code safety

## 15. Open Questions for Validation

1. How are uploaded files accessed in Python code? By name? By path?
2. What Python packages are pre-installed in the sandbox?
3. Can code install packages at runtime (`pip install`)?
4. What is the default and maximum execution timeout?
5. Are environment variables available? Which ones?
6. Is outbound network access allowed?
7. Do files persist across invocations within the same session?
8. What is the exact rate limit (requests/second)?
9. Are there separate stdout/stderr streams?
10. Are stack traces included in `executionError`?

**Validation Strategy:**
- Create test agent with code interpreter
- Execute various code samples
- Analyze trace output
- Document observed behavior
