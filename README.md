# ci-shell

Interactive shell for AWS Bedrock Code Interpreter.

Run commands, upload/download files, and manage sessions on a cloud-hosted
Code Interpreter environment -- all from your local terminal.

## Installation

```bash
pip install ci-shell
```

## Quick Start

### Configure AWS Credentials

ci-shell uses the standard AWS credential chain. Set up with any of:

```bash
# Option 1: AWS CLI
aws configure

# Option 2: Named profile
export AWS_PROFILE=my-profile

# Option 3: Explicit keys
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...

# Option 4: SSO
aws sso login --profile my-profile
```

### Run a Command

```bash
ci-shell exec "ls -la"
```

### Interactive Shell

```bash
ci-shell
ci-shell:session-name> ls -la
ci-shell:session-name> upload ./data.csv
ci-shell:session-name> download results.csv ./results.csv
ci-shell:session-name> exit
```

## Configuration

Create `~/.config/ci-shell/config.json`:

```json
{
  "ci_id": "your-code-interpreter-id",
  "region": "us-west-2",
  "profile": "your-aws-profile"
}
```

Or use CLI flags and environment variables:

| Setting | Flag | Env Var | Config Key |
|---------|------|---------|------------|
| CI ID | `--ci-id` | `CI_SHELL_CI_ID` | `ci_id` |
| Region | `--region` | `AWS_REGION` | `region` |
| Profile | `--profile` | `AWS_PROFILE` | `profile` |

## Commands

| Command | Description |
|---------|-------------|
| `ci-shell` | Launch interactive REPL |
| `ci-shell exec "command"` | Run a single command |
| `ci-shell start` | Create a new session |
| `ci-shell resume [name]` | Reconnect to a session |
| `ci-shell kill [name]` | Terminate a session |
| `ci-shell sessions` | List active sessions |
| `ci-shell upload <local> [remote]` | Upload a file (supports globs) |
| `ci-shell download <remote> [local]` | Download a file |
| `ci-shell info` | Show configuration and credential status |

## License

MIT
