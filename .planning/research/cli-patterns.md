# Interactive CLI Shell Patterns & Libraries Research

**Project:** Code Interpreter Shell (ci-shell)
**Research Focus:** Building interactive shell/REPL experiences
**Researched:** 2026-02-19
**Overall Confidence:** HIGH

---

## Executive Summary

Building an interactive shell CLI that wraps AWS AgentCore Code Interpreter requires careful selection of libraries and patterns from both the Python and Node.js ecosystems. This research identifies three critical architectural decisions:

1. **For Python:** `prompt_toolkit` is the gold standard for interactive shells (used by IPython, pgcli, and other production tools). It provides readline-like editing, history, tab completion, and syntax highlighting out-of-the-box with minimal dependencies.

2. **For Shell Wrapping:** The PTY (pseudo-terminal) pattern is essential. Tools like SSH, Docker, and kubectl all allocate pseudo-terminals (`-t` flag) to provide interactive experiences. Python's `pty` module and Node.js's `node-pty` enable this.

3. **For Session Management:** Follow tmux/AWS CLI patterns: use a client-server architecture with socket/file-based session storage in a user-specific directory (e.g., `~/.ci-shell/sessions/`).

The recommended architecture is a **Python CLI using prompt_toolkit for the interactive shell layer, boto3 Sessions for AWS state management, and local JSON files for session persistence**.

---

## Table of Contents

1. [Python Libraries for Interactive Shells](#1-python-libraries-for-interactive-shells)
2. [Node.js Alternatives](#2-nodejs-alternatives)
3. [Shell Wrapper Patterns](#3-shell-wrapper-patterns)
4. [Session Persistence Patterns](#4-session-persistence-patterns)
5. [File Transfer CLI Patterns](#5-file-transfer-cli-patterns)
6. [Signal Handling](#6-signal-handling)
7. [Output Streaming](#7-output-streaming)
8. [Recommendations for ci-shell](#8-recommendations-for-ci-shell)
9. [Sources](#9-sources)

---

## 1. Python Libraries for Interactive Shells

### 1.1 prompt_toolkit (RECOMMENDED)

**Confidence:** HIGH
**Sources:** [Official Docs](https://python-prompt-toolkit.readthedocs.io/), [GitHub](https://github.com/prompt-toolkit/python-prompt-toolkit)

#### What It Provides

prompt_toolkit is "a very advanced pure Python replacement for GNU readline" and framework for building full-screen terminal applications.

**Key Features:**
- **Text Editing:** Multi-line input with both Emacs and Vi key bindings
- **Syntax Highlighting:** Real-time syntax highlighting using Pygments lexers
- **Auto-completion:** Advanced code completion with context awareness
- **Auto-suggestions:** Fish-style suggestions based on history
- **History:** Reverse and forward incremental search (Ctrl+R)
- **Mouse Support:** Cursor positioning and scrolling
- **Unicode:** Full support including double-width characters (Chinese, etc.)
- **Cross-platform:** Linux, macOS, Windows

**Dependencies:** Only Pygments and wcwidth (lightweight)

**Architecture Strengths:**
- **No global state:** Multiple prompt instances can coexist
- **No I/O assumptions:** Works in telnet/SSH servers, asyncio processes
- **Pure Python:** No C extensions required

#### When to Use

Use prompt_toolkit when you need a production-quality interactive shell with:
- Multi-line editing
- History persistence
- Tab completion
- Syntax highlighting
- Custom key bindings

#### Production Examples

- **IPython:** The interactive Python shell (16.7k stars)
- **pgcli:** PostgreSQL CLI with auto-completion (12k+ stars)
- **ptpython:** Enhanced Python REPL
- **AWS SAM CLI:** Uses prompt_toolkit for interactive prompts

#### Basic Usage Pattern

```python
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory

session = PromptSession(
    history=FileHistory('~/.ci-shell/history'),
    auto_suggest=AutoSuggestFromHistory(),
)

while True:
    try:
        text = session.prompt('ci-shell> ')
        # Process command
    except KeyboardInterrupt:
        continue
    except EOFError:
        break
```

---

### 1.2 cmd Module (Built-in)

**Confidence:** HIGH
**Source:** [Python Docs](https://docs.python.org/3/library/cmd.html)

#### What It Provides

Python's built-in `cmd` module provides a framework for line-oriented command interpreters.

**Key Features:**
- **Command Dispatch:** Methods named `do_<command>()` handle commands
- **Help System:** Automatic help generation from docstrings
- **History:** Bash-like history when readline is available
- **Tab Completion:** Command and argument completion
- **Hooks:** `precmd()`, `postcmd()`, `preloop()`, `postloop()` for customization

**Implementation Details:**
- Commands parsed from `identchars` member
- Empty line repeats last command (configurable via `emptyline()`)
- `?` is a synonym for `help`
- `!` dispatches to `do_shell()`

#### When to Use

Use `cmd` for:
- Simple command-line tools
- Test harnesses
- Administrative utilities
- Quick prototypes

**Do NOT use for:**
- Multi-line input (not supported)
- Advanced syntax highlighting (limited)
- Modern auto-suggest features (not available)

#### Basic Usage Pattern

```python
import cmd

class CIShell(cmd.Cmd):
    intro = 'Welcome to CI Shell. Type help or ? to list commands.\n'
    prompt = 'ci-shell> '

    def do_exec(self, arg):
        """Execute code in the Code Interpreter"""
        # Implementation
        pass

    def do_exit(self, arg):
        """Exit the shell"""
        return True

    def complete_exec(self, text, line, begidx, endidx):
        # Provide completions for exec command
        pass

if __name__ == '__main__':
    CIShell().cmdloop()
```

---

### 1.3 click (Not for Interactive Shells)

**Confidence:** HIGH
**Source:** [Official Docs](https://click.palletsprojects.com/), [GitHub](https://github.com/pallets/click)

Click is **NOT suitable** for building interactive shells or REPLs. It excels at:
- Command-line argument parsing
- Nested subcommands
- Automatic help generation
- Option prompts (e.g., `@click.option("--name", prompt="Your name")`)

**Use click for:** The outer CLI wrapper (e.g., `ci-shell --session my-session`) but NOT for the interactive prompt loop itself.

#### Example: Click + prompt_toolkit Integration

```python
import click
from prompt_toolkit import PromptSession

@click.command()
@click.option('--session', '-s', help='Session ID to connect to')
def main(session):
    """CI Shell - Interactive shell for AWS Code Interpreter"""
    prompt_session = PromptSession()

    while True:
        try:
            text = prompt_session.prompt('ci-shell> ')
            # Process command
        except KeyboardInterrupt:
            continue
        except EOFError:
            break

if __name__ == '__main__':
    main()
```

---

### 1.4 Rich (Output Formatting Only)

**Confidence:** HIGH
**Source:** [GitHub](https://github.com/Textualize/rich)

Rich is **NOT for input handling**. It's for terminal output formatting.

**What It Provides:**
- Styled text (colors, bold, italic)
- Tables with borders and alignment
- Progress bars (multiple, flicker-free)
- Markdown rendering
- Syntax highlighting (via Pygments)
- Trees and columns
- Live displays with spinners

**For interactive input:** Use Textual (Rich's sister project) or combine Rich with prompt_toolkit.

#### Usage Pattern for ci-shell

```python
from rich.console import Console
from rich.syntax import Syntax
from rich.table import Table

console = Console()

# Display code execution results
code = "print('hello world')"
syntax = Syntax(code, "python", theme="monokai", line_numbers=True)
console.print(syntax)

# Display execution output
console.print("[green]Output:[/green]")
console.print("hello world")

# Display errors
console.print("[red]Error:[/red] NameError: name 'x' is not defined")
```

---

### 1.5 pexpect (Process Control)

**Confidence:** HIGH
**Source:** [Official Docs](https://pexpect.readthedocs.io/)

pexpect enables "script automation of interactive applications" by spawning child processes and controlling them as if a human were typing.

**Key Features:**
- Spawn and control child processes
- Pattern matching on output
- No external dependencies (pure Python)
- Uses Python's `pty` module

**Use Cases:**
- Automating SSH, FTP, telnet, passwd
- Software testing
- Duplicated installations across servers

**NOT needed for ci-shell:** AWS Code Interpreter is accessed via API, not by spawning a subprocess.

---

## 2. Node.js Alternatives

### 2.1 Node.js readline (Built-in, RECOMMENDED for Node)

**Confidence:** HIGH
**Source:** [Node.js Docs](https://nodejs.org/api/readline.html)

Node.js's built-in `readline` module provides comprehensive interactive CLI capabilities.

#### Key Features

- **Line Reading:** Reads from readable streams line-by-line
- **History Management:** Built-in history with configurable size (default: 30 lines)
  - Navigate with Ctrl+N (next) and Ctrl+P (previous)
  - `removeHistoryDuplicates` option
  - `'history'` event emitted on changes
- **Tab Completion:** Custom `completer` function
- **Line Editing:** Full TTY editing support
  - Ctrl+A/E (start/end), Ctrl+B/F (char movement)
  - Ctrl+H/D (delete), Ctrl+U/K (delete to start/end)
  - Ctrl+W (delete word left)
- **Cursor Control:** `cursorTo()`, `moveCursor()`, `clearLine()`, `clearScreenDown()`
- **Signal Handling:** Emits `SIGINT` (Ctrl+C), `SIGTSTP` (Ctrl+Z), `SIGCONT`

#### API Styles

**Promise-based (Modern):**
```javascript
import * as readline from 'node:readline/promises';

const rl = readline.createInterface({ input, output });
const answer = await rl.question('What do you think of Node.js? ');
```

**Async Iteration:**
```javascript
for await (const line of rl) {
  console.log(`Received: ${line}`);
}
```

#### Example: Interactive Shell

```javascript
import { createInterface } from 'node:readline/promises';
import { stdin, stdout } from 'node:process';

const rl = createInterface({
  input: stdin,
  output: stdout,
  prompt: 'ci-shell> ',
  history: loadHistory(),
  historySize: 100,
  completer: (line) => {
    const completions = ['exec', 'upload', 'download', 'ls', 'exit'];
    const hits = completions.filter((c) => c.startsWith(line));
    return [hits.length ? hits : completions, line];
  }
});

rl.prompt();

rl.on('line', async (line) => {
  // Process command
  await handleCommand(line);
  rl.prompt();
});

rl.on('SIGINT', () => {
  rl.question('Are you sure you want to exit? (y/n) ', (answer) => {
    if (answer.match(/^y(es)?$/i)) process.exit(0);
    else rl.prompt();
  });
});
```

---

### 2.2 Inquirer.js (Interactive Prompts)

**Confidence:** HIGH
**Source:** [GitHub](https://github.com/SBoudrias/Inquirer.js)

Inquirer.js provides "common interactive command line user interfaces" with diverse prompt types.

#### Supported Prompt Types

- Input, Select, Checkbox, Confirm
- Search, Password, Expand
- Editor (external editor integration)
- Number, Raw List

#### Key Features

- **Conditional Prompting:** Ask questions based on previous answers
- **Cancellation:** AbortSignal integration
- **Custom Streams:** Redirect I/O for testing
- **Extensibility:** Framework for custom prompts

#### When to Use

Use Inquirer.js for:
- Initial setup wizards (e.g., `ci-shell init`)
- Configuration prompts
- Multi-step workflows

**NOT for:** The main interactive shell loop (use readline for that).

#### Example: Session Setup

```javascript
import inquirer from 'inquirer';

const answers = await inquirer.prompt([
  {
    type: 'input',
    name: 'sessionName',
    message: 'Session name:',
    default: 'default'
  },
  {
    type: 'list',
    name: 'region',
    message: 'AWS Region:',
    choices: ['us-east-1', 'us-west-2', 'eu-west-1']
  }
]);
```

---

### 2.3 prompts (Lightweight Alternative)

**Confidence:** MEDIUM
**Source:** [GitHub](https://github.com/terkelg/prompts)

prompts is a lightweight alternative to Inquirer.js.

**Key Differences:**
- No big dependencies (Inquirer.js is more modular)
- Unified design across all prompt types
- Promise/async-await based
- Individual prompts can be used independently
- Supports answer injection for testing

**When to Use:** If you prefer a simpler, less modular alternative to Inquirer.js for initial setup flows.

---

### 2.4 blessed (Full-Screen TUIs, NOT for Shells)

**Confidence:** HIGH
**Source:** [GitHub](https://github.com/chjj/blessed)

blessed is "a curses-like library" for building full-screen terminal UIs.

**Best for:**
- Text editors
- Dashboards
- File managers
- System monitoring tools

**NOT suitable for:**
- Line-by-line interactive shells
- REPL experiences
- Simple command prompts

The overhead and full-screen rendering model is unnecessary for shell-like tools.

---

### 2.5 Ink (React for Terminals)

**Confidence:** HIGH
**Source:** [GitHub](https://github.com/vadimdemedes/ink)

Ink is "the same component-based UI building experience that React offers in the browser, but for command-line apps."

**Use Cases:**
- Complex terminal UIs with multiple components
- Applications needing React state management
- Rich interactive CLIs (GitHub Copilot CLI, Cloudflare Wrangler)

**When to Use:** If you need a sophisticated multi-component UI in the terminal and are comfortable with React patterns.

**Overkill for:** Simple shell wrappers (use readline instead).

---

### 2.6 node-pty (Pseudo-terminal Bindings)

**Confidence:** HIGH
**Source:** [GitHub](https://github.com/microsoft/node-pty)

node-pty provides `forkpty(3)` bindings for Node.js, enabling spawning processes with pseudo-terminals.

#### Key Features

- **Process Spawning:** `pty.spawn()` creates child processes with PTYs
- **Data Exchange:** `onData()` listeners and `write()` methods
- **Terminal Control:** `resize()` for dynamic resizing
- **Flow Control:** XON/XOFF control codes

#### Use Cases

1. Terminal emulators (VS Code, Hyper)
2. Making programs think they're in a terminal
3. Server-based terminal access

**Platform Support:** Linux, macOS, Windows (conpty API on Windows 1809+)

#### When NOT to Use

node-pty is for **local process spawning with PTY allocation**. For ci-shell, which communicates with a **remote API (AWS Code Interpreter)**, you don't need PTY allocation. The API handles execution remotely.

**Use node-pty only if:** You're building a terminal emulator or wrapping a local subprocess.

---

## 3. Shell Wrapper Patterns

### 3.1 The PTY (Pseudo-Terminal) Pattern

**Confidence:** HIGH
**Sources:** SSH man page, Docker docs, Python pty module, node-pty

#### What is PTY Allocation?

A **pseudo-terminal (PTY)** creates a pair of master/slave file descriptors that simulate a terminal. This allows programs to interact with child processes as if they were running in a real terminal.

#### Why PTY Matters

Many programs behave differently when connected to a terminal vs a pipe:
- **With PTY:** Colored output, interactive prompts, full-screen apps
- **Without PTY:** Raw output, no interactivity, buffered I/O

#### Common Patterns

**SSH:**
```bash
ssh -t user@host command   # Force PTY allocation
ssh -T user@host command   # Disable PTY allocation
```

**Docker:**
```bash
docker exec -it container bash   # -i (interactive) + -t (TTY)
```
- `-i` keeps STDIN open
- `-t` allocates a pseudo-TTY

**kubectl:**
```bash
kubectl exec -it pod -- bash   # Same -it pattern
```

#### Python PTY Module

**Available Functions:**
- `openpty()` - Open a PTY master/slave pair
- `fork()` - Fork and make child a session leader with controlling terminal
- `spawn(argv, master_read, stdin_read)` - Create spawned process with PTY

**Example:**
```python
import pty
import os

def read(fd):
    data = os.read(fd, 1024)
    return data

pty.spawn('/bin/bash', read)
```

**Limitations:** "No signal handling. Doesn't set slave termios and window size."

#### Node.js node-pty

```javascript
import * as pty from 'node-pty';

const ptyProcess = pty.spawn('bash', [], {
  name: 'xterm-color',
  cols: 80,
  rows: 30,
  cwd: process.env.HOME,
  env: process.env
});

ptyProcess.onData((data) => {
  console.log(data);
});

ptyProcess.write('ls -la\r');
ptyProcess.resize(100, 40);
```

---

### 3.2 Client-Server Architecture (tmux Pattern)

**Confidence:** HIGH
**Source:** [tmux man page](https://man7.org/linux/man-pages/man1/tmux.1.html)

#### How tmux Works

tmux uses a client-server architecture for session persistence:

1. **Server Process:** Manages all sessions, windows, and panes
2. **Client Processes:** Connect to server via Unix domain socket
3. **Socket Location:** `/tmp/tmux-UID/default` (or `TMUX_TMPDIR`)

#### Key Patterns

**Session Persistence:**
- Sessions survive client disconnection
- Server process keeps sessions alive
- No disk storage required (state in memory)

**Socket Security:**
- Socket directory must not be world-readable/writable/executable
- Per-user isolation via UID in path

**Detach/Attach:**
```bash
tmux                    # Start server, create session, attach client
tmux detach            # Detach client (Ctrl+b d)
tmux attach            # Reattach to session
tmux list-sessions     # List available sessions
```

#### Applying to ci-shell

**Pattern to Follow:**
1. Store session state in `~/.ci-shell/sessions/<session-id>.json`
2. Track active sessions in `~/.ci-shell/sessions/active.json`
3. Allow detach/reattach with `ci-shell attach <session-id>`

**Do NOT need:** Client-server architecture (AWS API is the "server")

---

### 3.3 Escape Character Mechanism (SSH Pattern)

**Confidence:** MEDIUM
**Source:** [SSH man page](https://man7.org/linux/man-pages/man1/ssh.1.html)

SSH uses an escape character (default `~`) to control sessions:

- `~.` - Disconnect
- `~^Z` - Background SSH
- `~B` - Send BREAK to remote system
- `~R` - Request rekeying

**Requirements:**
- Must follow a newline to be interpreted
- Allows session control without closing the connection

#### Applying to ci-shell

Consider a similar pattern for ci-shell:
- `Ctrl+]` followed by a command character
- Example: `Ctrl+] d` to detach from session
- Example: `Ctrl+] u` to upload file
- Example: `Ctrl+] h` for help

**Implementation:**
```python
from prompt_toolkit.key_binding import KeyBindings

bindings = KeyBindings()

@bindings.add('c-]')
def _(event):
    event.app.current_buffer.insert_text('\x1d')  # Insert escape marker
```

---

## 4. Session Persistence Patterns

### 4.1 File-Based Session Storage

**Confidence:** HIGH
**Sources:** AWS CLI docs, tmux, boto3 docs

#### AWS CLI Pattern

**Storage Locations:**
- **Credentials:** `~/.aws/credentials` (INI format)
- **Config:** `~/.aws/config` (INI format)

**Structure:**
```ini
# ~/.aws/credentials
[default]
aws_access_key_id = AKIAIOSFODNN7EXAMPLE
aws_secret_access_key = wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY

[profile1]
aws_access_key_id = ...

# ~/.aws/config
[default]
region = us-east-1
output = json

[profile profile1]
region = us-west-2
```

**Key Principles:**
1. Separate credentials from configuration
2. Support multiple named profiles
3. Use standard formats (INI, JSON)
4. User-specific directory (`~/.aws/`)

#### Boto3 Session Pattern

**Session Object:**
```python
import boto3

# Default session (auto-created)
client = boto3.client('s3')

# Custom session
session = boto3.Session(
    aws_access_key_id='...',
    aws_secret_access_key='...',
    region_name='us-east-1',
    profile_name='my-profile'
)

client = session.client('s3')
```

**Important:** Session objects are **NOT thread-safe**. Create a new session per thread.

---

### 4.2 Recommended Session Structure for ci-shell

**Directory Structure:**
```
~/.ci-shell/
├── config.json              # Global configuration
├── credentials.json         # AWS credentials (if needed)
├── history                  # Command history
└── sessions/
    ├── active.json          # List of active sessions
    ├── session-abc123.json  # Session state
    └── session-def456.json
```

**Session State Format:**
```json
{
  "session_id": "abc123",
  "name": "my-session",
  "created_at": "2026-02-19T10:30:00Z",
  "last_active": "2026-02-19T12:45:00Z",
  "status": "active",
  "code_interpreter": {
    "execution_id": "exec-xyz789",
    "files": [
      {"name": "data.csv", "size": 1024, "uploaded_at": "2026-02-19T10:35:00Z"}
    ]
  },
  "aws": {
    "region": "us-east-1",
    "profile": "default"
  }
}
```

**Active Sessions Tracking:**
```json
{
  "sessions": [
    {
      "session_id": "abc123",
      "name": "my-session",
      "status": "active",
      "last_active": "2026-02-19T12:45:00Z"
    }
  ]
}
```

---

### 4.3 History Persistence

**Pattern from prompt_toolkit:**
```python
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory

session = PromptSession(
    history=FileHistory('~/.ci-shell/history')
)
```

**File Format:** Plain text, one command per line.

**IPython Pattern:**
IPython uses SQLite for history storage (`~/.ipython/profile_default/history.sqlite`) to support:
- Timestamped history
- Multi-line command support
- Session metadata
- Search/replay capabilities

**Recommendation for ci-shell:** Start with `FileHistory` (simple), migrate to SQLite if advanced features needed.

---

## 5. File Transfer CLI Patterns

### 5.1 Bidirectional Transfer Patterns

**Confidence:** HIGH
**Sources:** Docker docs, kubectl docs, rsync docs

#### Docker cp Pattern

**Syntax:**
```bash
# Host to container
docker cp ./local_file CONTAINER:/destination

# Container to host
docker cp CONTAINER:/source/path /local/destination

# Streaming via tar
docker cp - CONTAINER:/path < archive.tar
```

**Key UX Features:**
- Path format distinguishes local vs remote (colon separator)
- Behaves like Unix `cp -a` (recursive for directories)
- Works with stopped or running containers
- `-a` flag preserves ownership
- `-L` flag follows symlinks

#### kubectl cp Pattern

**Syntax:**
```bash
# Local to pod
kubectl cp ./local_file pod-name:/destination

# Pod to local
kubectl cp pod-name:/source ./local_file

# With namespace
kubectl cp namespace/pod-name:/path ./local_file

# Specify container
kubectl cp pod-name:/path ./local_file -c container-name
```

**Requirements:** `tar` must be installed in container.

#### rsync Pattern

**Syntax:**
```bash
rsync -avz source/ user@remote:destination/
```

**Efficiency Mechanism:**
- **Rolling checksum:** Only transmit changed blocks
- **Generator → Sender → Receiver pipeline**
- Reorders/relocates data blocks are recognized
- Checksum validation with reprocessing on failure

**Note:** Documentation doesn't explicitly address interrupted transfer resumption.

---

### 5.2 Recommended Patterns for ci-shell

**Commands:**
```bash
# Upload file
ci-shell> upload ./local/data.csv /workspace/data.csv

# Download file
ci-shell> download /workspace/output.txt ./local/output.txt

# List files in workspace
ci-shell> ls /workspace

# Batch upload with glob
ci-shell> upload ./data/*.csv /workspace/
```

**Implementation Approach:**
1. Use AWS Code Interpreter file upload/download APIs
2. Show progress bar with Rich or tqdm
3. Support glob patterns for batch operations
4. Display confirmation after transfer

**Example with Rich:**
```python
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

with Progress(
    TextColumn("[bold blue]{task.description}"),
    BarColumn(),
    TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    TimeRemainingColumn(),
) as progress:
    task = progress.add_task("Uploading data.csv...", total=file_size)

    # Upload in chunks
    for chunk in read_chunks(file_path):
        upload_chunk(chunk)
        progress.update(task, advance=len(chunk))
```

---

## 6. Signal Handling

### 6.1 Python Signal Handling

**Confidence:** HIGH
**Source:** [Python signal module docs](https://docs.python.org/3/library/signal.html)

#### How It Works

**Execution Model:**
1. Low-level C signal handler sets a flag
2. Python signal handler executes at next bytecode instruction
3. Prevents corruption of Python's internal state

#### Common Terminal Signals

**SIGINT (Ctrl+C):**
```python
import signal

def sigint_handler(signum, frame):
    print('\nGracefully shutting down...')
    exit(0)

signal.signal(signal.SIGINT, sigint_handler)
```

**Default behavior:** Raises `KeyboardInterrupt`

**SIGTSTP (Ctrl+Z):**
```python
def sigtstp_handler(signum, frame):
    print('\nProcess suspended')
    # Cleanup code
    signal.signal(signal.SIGTSTP, signal.SIG_DFL)
    os.kill(os.getpid(), signal.SIGTSTP)

signal.signal(signal.SIGTSTP, sigtstp_handler)
```

**SIGTERM:**
```python
def sigterm_handler(signum, frame):
    print('Termination signal received')
    exit(0)

signal.signal(signal.SIGTERM, sigterm_handler)
```

#### Best Practices

**1. Set flags instead of complex logic:**
```python
# ❌ BAD - Risk of deadlock
def bad_handler(signum, frame):
    with lock:  # Dangerous!
        cleanup()

# ✅ GOOD - Set a flag
shutdown_requested = False

def good_handler(signum, frame):
    global shutdown_requested
    shutdown_requested = True
```

**2. Use signal masks for critical sections:**
```python
signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGINT})
try:
    # Critical code
    pass
finally:
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT})
```

**3. Handle SIGPIPE (broken pipe):**
```python
def main():
    try:
        for x in range(10000):
            print("output")
        sys.stdout.flush()
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(1)
```

**4. Use wakeup file descriptors for event loops:**
```python
import signal
import socket

interrupt_read, interrupt_write = socket.socketpair()

def handler(signum, frame):
    interrupt_write.send(b'\0')

signal.signal(signal.SIGINT, handler)
signal.set_wakeup_fd(interrupt_write.fileno())
```

**5. Avoid exceptions in signal handlers:**
```python
# ❌ RISKY - Exception can occur anywhere
def risky_handler(signum, frame):
    raise KeyboardInterrupt()

# ✅ BETTER - Set flag
def safe_handler(signum, frame):
    global should_exit
    should_exit = True
```

#### Limitations

- **Main thread only:** Signal handlers can only be installed from main thread
- **Synchronous errors:** SIGFPE, SIGSEGV cannot be reliably caught
- **Long C operations:** Won't be interrupted (regex, etc.)
- **Limited with threading:** Handlers run in main thread

---

### 6.2 Node.js Signal Handling

**Confidence:** HIGH
**Source:** [Node.js process docs](https://nodejs.org/api/process.html)

#### Basic Pattern

```javascript
import process from 'node:process';

process.on('SIGINT', () => {
  console.log('Received SIGINT');
  process.exit(0);
});

process.on('SIGTERM', () => {
  console.log('Received SIGTERM');
  process.exit(0);
});

// Keep process running
process.stdin.resume();
```

#### Key Behaviors

- **SIGINT:** Default terminates with exit code `128 + signal number`
- Installing listener removes default behavior
- **SIGTERM:** Resets terminal mode and exits (not supported on Windows)
- **SIGKILL:** Cannot have listener (unconditionally terminates)
- **SIGSTOP:** Cannot have listener
- **Signals NOT available in Worker threads**

#### Example: Graceful Shutdown

```javascript
let isShuttingDown = false;

function shutdown(signal) {
  if (isShuttingDown) return;
  isShuttingDown = true;

  console.log(`\nReceived ${signal}. Cleaning up...`);

  // Cleanup code
  saveSessionState();
  closeConnections();

  process.exit(0);
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
```

---

### 6.3 Recommended Signal Handling for ci-shell

**Python Implementation:**
```python
import signal
import sys

class CIShell:
    def __init__(self):
        self.should_exit = False
        self.setup_signal_handlers()

    def setup_signal_handlers(self):
        signal.signal(signal.SIGINT, self.handle_sigint)
        signal.signal(signal.SIGTERM, self.handle_sigterm)

    def handle_sigint(self, signum, frame):
        """Handle Ctrl+C"""
        if self.should_exit:
            print("\nForce exit")
            sys.exit(1)
        else:
            print("\nPress Ctrl+C again to exit")
            self.should_exit = True

    def handle_sigterm(self, signum, frame):
        """Handle termination request"""
        print("\nShutting down gracefully...")
        self.save_session()
        sys.exit(0)

    def save_session(self):
        """Save session state before exit"""
        # Implementation
        pass
```

---

## 7. Output Streaming

### 7.1 Real-Time Progress Display

**Confidence:** HIGH
**Sources:** tqdm, Rich documentation

#### tqdm Pattern

**How it Works:**
- Uses carriage return (`\r`) and line feed (`\n`) control characters
- Smart update skipping to prevent flickering
- Configurable intervals (`mininterval`, `maxinterval`)
- Approximately 60 nanoseconds overhead per iteration

**Example:**
```python
from tqdm import tqdm
import time

for i in tqdm(range(100)):
    time.sleep(0.1)
```

**Nested Progress Bars:**
```python
from tqdm import tqdm

for i in tqdm(range(10), desc="Outer"):
    for j in tqdm(range(100), desc="Inner", leave=False):
        time.sleep(0.01)
```

#### Rich Pattern

**Status Display (Non-blocking):**
```python
from rich.console import Console
from rich.status import Status
import time

console = Console()

with console.status("Processing...", spinner="dots"):
    time.sleep(3)
```

**Progress Bars:**
```python
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

with Progress(
    TextColumn("[bold blue]{task.description}"),
    BarColumn(),
    TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
    TimeRemainingColumn(),
) as progress:
    task1 = progress.add_task("Downloading...", total=1000)
    task2 = progress.add_task("Processing...", total=500)

    while not progress.finished:
        progress.update(task1, advance=10)
        progress.update(task2, advance=5)
        time.sleep(0.1)
```

---

### 7.2 Streaming vs Buffered Output

**Pattern:** Distinguish between real-time streaming and buffered output.

**Real-Time (unbuffered):**
```python
import sys

# Force flush after each write
print("Output", flush=True)

# Or set unbuffered mode
sys.stdout = os.fdopen(sys.stdout.fileno(), 'w', buffering=1)
```

**Buffered (for performance):**
```python
output_buffer = []

for i in range(1000):
    output_buffer.append(f"Line {i}")

print("\n".join(output_buffer))
```

#### Recommended Pattern for ci-shell

**Code Execution Output:**
1. **Stream stdout/stderr in real-time** as it arrives from Code Interpreter API
2. **Buffer small outputs** (< 100 lines) for display
3. **Truncate large outputs** with option to save to file

**Example:**
```python
from rich.console import Console

console = Console()

# Stream execution output
console.print("[yellow]Executing code...[/yellow]")

for chunk in code_interpreter.stream_output():
    console.print(chunk, end='')

console.print("\n[green]Execution complete[/green]")
```

---

### 7.3 Syntax Highlighting for Output

**Pattern from pgcli:**
```python
from pygments import highlight
from pygments.lexers import PythonLexer
from pygments.formatters import TerminalFormatter

code = """
def hello():
    print('world')
"""

highlighted = highlight(code, PythonLexer(), TerminalFormatter())
print(highlighted)
```

**With Rich:**
```python
from rich.syntax import Syntax
from rich.console import Console

console = Console()

code = """
def hello():
    print('world')
"""

syntax = Syntax(code, "python", theme="monokai", line_numbers=True)
console.print(syntax)
```

---

## 8. Recommendations for ci-shell

### 8.1 Recommended Architecture

**Language:** Python 3.11+

**Core Libraries:**
- **Interactive Shell:** `prompt_toolkit` (history, completion, syntax highlighting)
- **CLI Framework:** `click` (command parsing, option handling)
- **Output Formatting:** `rich` (styled output, progress bars, tables)
- **AWS Integration:** `boto3` (AWS API access)
- **Signal Handling:** Built-in `signal` module

**Directory Structure:**
```
ci-shell/
├── ci_shell/
│   ├── __init__.py
│   ├── cli.py              # Click commands
│   ├── shell.py            # prompt_toolkit shell
│   ├── session.py          # Session management
│   ├── executor.py         # Code Interpreter API calls
│   ├── file_transfer.py    # Upload/download
│   └── config.py           # Configuration
├── tests/
├── pyproject.toml
└── README.md
```

---

### 8.2 Implementation Roadmap

**Phase 1: Basic Shell**
- [ ] Set up Click CLI with `ci-shell` command
- [ ] Implement prompt_toolkit shell with history
- [ ] Basic command parsing (exec, exit)
- [ ] Signal handling (Ctrl+C, Ctrl+D)

**Phase 2: AWS Integration**
- [ ] Boto3 session management
- [ ] Code Interpreter API integration
- [ ] Execute code and display output
- [ ] Stream stdout/stderr

**Phase 3: Session Management**
- [ ] Session state persistence (`~/.ci-shell/sessions/`)
- [ ] Create/attach/detach/list sessions
- [ ] Session metadata (created, last active)

**Phase 4: File Transfer**
- [ ] Upload command with progress bar
- [ ] Download command with progress bar
- [ ] List files in workspace
- [ ] Batch upload with glob patterns

**Phase 5: Advanced Features**
- [ ] Tab completion for commands
- [ ] Syntax highlighting for code input
- [ ] Auto-suggestions from history
- [ ] Multi-line code input
- [ ] Command history search (Ctrl+R)

**Phase 6: Polish**
- [ ] Error handling and user feedback
- [ ] Configuration file support
- [ ] Documentation and help text
- [ ] Unit and integration tests

---

### 8.3 Code Skeleton

**cli.py (Click wrapper):**
```python
import click
from .shell import CIShell

@click.group()
def cli():
    """CI Shell - Interactive shell for AWS Code Interpreter"""
    pass

@cli.command()
@click.option('--session', '-s', help='Session ID to connect to')
@click.option('--region', default='us-east-1', help='AWS region')
@click.option('--profile', default='default', help='AWS profile')
def shell(session, region, profile):
    """Start interactive shell"""
    ci_shell = CIShell(session=session, region=region, profile=profile)
    ci_shell.run()

@cli.command()
def list_sessions():
    """List all sessions"""
    # Implementation
    pass

if __name__ == '__main__':
    cli()
```

**shell.py (prompt_toolkit shell):**
```python
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import WordCompleter
from rich.console import Console
import signal
import sys

class CIShell:
    def __init__(self, session=None, region='us-east-1', profile='default'):
        self.session_id = session
        self.region = region
        self.profile = profile
        self.console = Console()
        self.should_exit = False

        # Setup prompt session
        self.prompt_session = PromptSession(
            history=FileHistory('~/.ci-shell/history'),
            auto_suggest=AutoSuggestFromHistory(),
            completer=WordCompleter(['exec', 'upload', 'download', 'ls', 'exit']),
        )

        # Setup signal handlers
        signal.signal(signal.SIGINT, self.handle_sigint)
        signal.signal(signal.SIGTERM, self.handle_sigterm)

    def run(self):
        """Main shell loop"""
        self.console.print("[bold green]Welcome to CI Shell[/bold green]")
        self.console.print(f"Session: {self.session_id or 'new'}")
        self.console.print("Type 'help' for commands, 'exit' to quit\n")

        while not self.should_exit:
            try:
                text = self.prompt_session.prompt('ci-shell> ')
                self.handle_command(text)
            except KeyboardInterrupt:
                continue
            except EOFError:
                break

        self.console.print("\n[yellow]Goodbye![/yellow]")

    def handle_command(self, text):
        """Process user command"""
        parts = text.strip().split()
        if not parts:
            return

        command = parts[0]
        args = parts[1:]

        if command == 'exit':
            self.should_exit = True
        elif command == 'exec':
            self.execute_code(' '.join(args))
        elif command == 'upload':
            self.upload_file(args[0], args[1] if len(args) > 1 else None)
        elif command == 'download':
            self.download_file(args[0], args[1] if len(args) > 1 else None)
        elif command == 'ls':
            self.list_files(args[0] if args else '/')
        elif command == 'help':
            self.show_help()
        else:
            self.console.print(f"[red]Unknown command: {command}[/red]")

    def execute_code(self, code):
        """Execute code in Code Interpreter"""
        self.console.print(f"[yellow]Executing:[/yellow] {code}")
        # TODO: Call Code Interpreter API
        self.console.print("[green]Done[/green]")

    def upload_file(self, local_path, remote_path):
        """Upload file to workspace"""
        # TODO: Implement with progress bar
        pass

    def download_file(self, remote_path, local_path):
        """Download file from workspace"""
        # TODO: Implement with progress bar
        pass

    def list_files(self, path):
        """List files in workspace"""
        # TODO: Implement
        pass

    def show_help(self):
        """Display help text"""
        self.console.print("""
[bold]Available Commands:[/bold]
  exec <code>              Execute Python code
  upload <local> [remote]  Upload file to workspace
  download <remote> [local] Download file from workspace
  ls [path]                List files in workspace
  exit                     Exit shell
        """)

    def handle_sigint(self, signum, frame):
        """Handle Ctrl+C"""
        if self.should_exit:
            self.console.print("\n[red]Force exit[/red]")
            sys.exit(1)
        else:
            self.console.print("\n[yellow]Press Ctrl+C again to exit[/yellow]")
            self.should_exit = True

    def handle_sigterm(self, signum, frame):
        """Handle termination"""
        self.console.print("\n[yellow]Shutting down gracefully...[/yellow]")
        # Save session state
        sys.exit(0)
```

---

## 9. Sources

### High Confidence (Official Documentation)

- [prompt_toolkit Official Docs](https://python-prompt-toolkit.readthedocs.io/)
- [Python cmd Module Docs](https://docs.python.org/3/library/cmd.html)
- [Python signal Module Docs](https://docs.python.org/3/library/signal.html)
- [Python pty Module Source](https://github.com/python/cpython/blob/main/Lib/pty.py)
- [Node.js readline Docs](https://nodejs.org/api/readline.html)
- [Node.js process Docs](https://nodejs.org/api/process.html)
- [Click Official Docs](https://click.palletsprojects.com/)
- [Rich GitHub](https://github.com/Textualize/rich)
- [pexpect Official Docs](https://pexpect.readthedocs.io/)
- [Docker exec Reference](https://docs.docker.com/engine/reference/commandline/exec/)
- [kubectl cp Reference](https://kubectl.docs.kubernetes.io/references/kubectl/cp/)
- [SSH man page](https://man7.org/linux/man-pages/man1/ssh.1.html)
- [tmux man page](https://man7.org/linux/man-pages/man1/tmux.1.html)
- [Boto3 Session Guide](https://docs.aws.amazon.com/boto3/latest/guide/session.html)
- [rsync How It Works](https://rsync.samba.org/how-rsync-works.html)

### Medium Confidence (GitHub Repositories)

- [prompt_toolkit GitHub](https://github.com/prompt-toolkit/python-prompt-toolkit)
- [Inquirer.js GitHub](https://github.com/SBoudrias/Inquirer.js)
- [prompts GitHub](https://github.com/terkelg/prompts)
- [blessed GitHub](https://github.com/chjj/blessed)
- [Ink GitHub](https://github.com/vadimdemedes/ink)
- [node-pty GitHub](https://github.com/microsoft/node-pty)
- [IPython GitHub](https://github.com/ipython/ipython)
- [tqdm GitHub](https://github.com/tqdm/tqdm)
- [pgcli GitHub](https://github.com/dbcli/pgcli)
- [xonsh Official Site](https://xon.sh/)
- [fish shell Official Site](https://fishshell.com/)

### Sources Not Used (Insufficient Information)

- AWS Bedrock Samples (no specific CLI patterns found)
- Jupyter client-kernel architecture (landing page only)
- mitmproxy streaming patterns (overview page only)
- pytest output streaming (basic example only)
- ruff real-time feedback (emphasis on speed, not detailed patterns)

---

## Appendix: Decision Matrix

| Concern | Python Choice | Node.js Choice | Rationale |
|---------|--------------|----------------|-----------|
| **Interactive Shell** | prompt_toolkit | readline | Both are excellent; prompt_toolkit has more features |
| **Command Parsing** | click | yargs | Both work; click integrates well with Python ecosystem |
| **Output Formatting** | rich | chalk + ora | Rich provides comprehensive terminal formatting |
| **History** | FileHistory (prompt_toolkit) | Built-in (readline) | Both use file-based storage |
| **Tab Completion** | prompt_toolkit | readline | Both support custom completers |
| **Signal Handling** | signal module | process.on() | Both adequate; Python has more complexity |
| **Progress Bars** | tqdm or rich | cli-progress | Rich preferred for consistency |
| **Session Storage** | JSON files | JSON files | Simple and effective for both |
| **AWS Integration** | boto3 | @aws-sdk/client-* | boto3 is more mature and widely used |

**Overall Recommendation:** **Python with prompt_toolkit, click, rich, and boto3**

Rationale:
- AWS SDK is more mature in Python (boto3)
- prompt_toolkit is production-proven (IPython, pgcli)
- Rich provides excellent output formatting
- Python has better AWS ecosystem support
- Simpler to integrate AWS APIs with interactive shell

---

**End of Research Document**
