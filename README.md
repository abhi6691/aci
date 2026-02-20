# aci

Interactive shell for AWS Bedrock Code Interpreter.

Run commands, upload/download files, and manage sessions on a cloud-hosted
Code Interpreter environment -- all from your local terminal.

## Installation

```bash
pip install aci
```

## Quick Start

### Configure AWS Credentials

aci uses the standard AWS credential chain. Set up with any of:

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
aci exec "ls -la"
```

### Interactive Shell

```bash
aci
aci:session-name> ls -la
aci:session-name> upload ./data.csv
aci:session-name> download results.csv ./results.csv
aci:session-name> exit
```

## Configuration

Create `~/.config/aci/config.json`:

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
| CI ID | `--ci-id` | `ACI_CI_ID` | `ci_id` |
| Region | `--region` | `AWS_REGION` | `region` |
| Profile | `--profile` | `AWS_PROFILE` | `profile` |

## Commands

| Command | Description |
|---------|-------------|
| `aci` | Launch interactive REPL |
| `aci exec "command"` | Run a single command |
| `aci start` | Create a new session |
| `aci resume [name]` | Reconnect to a session |
| `aci kill [name]` | Terminate a session |
| `aci sessions` | List active sessions |
| `aci upload <local> [remote]` | Upload a file (supports globs) |
| `aci download <remote> [local]` | Download a file |
| `aci info` | Show configuration and credential status |

## License

MIT
