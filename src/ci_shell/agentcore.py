"""AgentCore Code Interpreter client with direct invoke_code_interpreter API."""

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound
from dataclasses import dataclass
from typing import Optional


@dataclass
class CommandResult:
    """Structured result from an invoke_code_interpreter call.

    Attributes:
        stdout: Standard output from command/code execution.
        stderr: Standard error output from command execution.
        exit_code: Process exit code (0 = success).
        execution_time: Execution duration in seconds.
        is_error: True if the tool reported an error.
        task_id: Async task identifier (from startCommandExecution/getTask).
        task_status: Async task status (running/completed/failed).
        content_text: Text content from executeCode responses.
    """

    stdout: str = ""
    stderr: str = ""
    exit_code: Optional[int] = None
    execution_time: Optional[float] = None
    is_error: bool = False
    task_id: Optional[str] = None
    task_status: Optional[str] = None
    content_text: str = ""


class AgentCoreClient:
    """Thin wrapper around boto3 bedrock-agentcore client for Code Interpreter.

    Uses invoke_code_interpreter for direct command/code execution without LLM.
    Manages sessions via start/stop_code_interpreter_session.
    """

    def __init__(
        self,
        region: str,
        profile: str,
        ci_identifier: str = "aws.codeinterpreter.v1",
    ) -> None:
        self.region = region
        self.profile = profile
        self.ci_identifier = ci_identifier
        self._client = None

    @property
    def client(self):
        """Lazy-create and return the bedrock-agentcore boto3 client."""
        if self._client is None:
            config = Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
                connect_timeout=60,
                read_timeout=120,
            )
            try:
                session = boto3.Session(
                    profile_name=self.profile,
                    region_name=self.region,
                )
                self._client = session.client(
                    "bedrock-agentcore",
                    config=config,
                    endpoint_url=f"https://bedrock-agentcore.{self.region}.amazonaws.com",
                )
            except ProfileNotFound:
                raise RuntimeError(
                    f"AWS profile '{self.profile}' not found. "
                    f"Check ~/.aws/credentials or run "
                    f"'aws configure --profile {self.profile}'."
                )
            except NoCredentialsError:
                raise RuntimeError(
                    "AWS credentials not found. Configure using one of:\n"
                    "  1. Run 'aws configure'\n"
                    "  2. Set AWS_PROFILE environment variable\n"
                    "  3. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY\n"
                    "  4. Use IAM role (if running on EC2/ECS/Lambda)\n"
                    "  5. Use 'aws sso login --profile PROFILE'"
                )
        return self._client

    def start_session(self, name: str, timeout_seconds: int = 3600) -> str:
        """Create a new Code Interpreter session.

        Args:
            name: Friendly session name.
            timeout_seconds: Session idle timeout (60-28800, default 3600).

        Returns:
            Server-generated session ID.
        """
        try:
            response = self.client.start_code_interpreter_session(
                codeInterpreterIdentifier=self.ci_identifier,
                name=name,
                sessionTimeoutSeconds=timeout_seconds,
            )
            return response["sessionId"]
        except ClientError as e:
            self._handle_client_error(e)

    def stop_session(self, session_id: str) -> None:
        """Terminate a Code Interpreter session.

        Args:
            session_id: Session ID from start_session.
        """
        try:
            self.client.stop_code_interpreter_session(
                codeInterpreterIdentifier=self.ci_identifier,
                sessionId=session_id,
            )
        except ClientError as e:
            self._handle_client_error(e)

    def execute_command(self, session_id: str, command: str) -> CommandResult:
        """Execute a terminal command via PTY.

        Args:
            session_id: Active session ID.
            command: Shell command to execute.

        Returns:
            CommandResult with stdout, stderr, exit_code, execution_time.
        """
        return self._invoke(session_id, "executeCommand", {"command": command})

    def execute_code(
        self, session_id: str, code: str, language: str = "python"
    ) -> CommandResult:
        """Execute code in the specified language.

        Args:
            session_id: Active session ID.
            code: Code to execute.
            language: Programming language (default: python).

        Returns:
            CommandResult with content_text for output.
        """
        return self._invoke(
            session_id, "executeCode", {"language": language, "code": code}
        )

    def write_files(
        self, session_id: str, files: list[dict]
    ) -> CommandResult:
        """Write files to the Code Interpreter environment.

        Sends file content via the writeFiles tool. Each file is specified
        as a dict with 'path' (remote destination) and 'text' (content).

        Args:
            session_id: Active session ID.
            files: List of file dicts, each with keys:
                - path (str): Remote file path (relative to CI working dir).
                - text (str): File content as text string.

        Returns:
            CommandResult with content_text confirming write status.
        """
        return self._invoke(session_id, "writeFiles", {"content": files})

    def read_files(
        self, session_id: str, paths: list[str]
    ) -> CommandResult:
        """Read files from the Code Interpreter environment.

        Retrieves file content via the readFiles tool. Content is returned
        in the content_text field of CommandResult.

        Args:
            session_id: Active session ID.
            paths: List of remote file paths to read.

        Returns:
            CommandResult with content_text containing file content.
        """
        return self._invoke(session_id, "readFiles", {"paths": paths})

    def start_async_command(self, session_id: str, command: str) -> str:
        """Start a long-running command asynchronously.

        Args:
            session_id: Active session ID.
            command: Shell command to execute.

        Returns:
            Task ID for polling with get_task.
        """
        result = self._invoke(
            session_id, "startCommandExecution", {"command": command}
        )
        return result.task_id

    def get_task(self, session_id: str, task_id: str) -> CommandResult:
        """Poll status of an async command.

        Args:
            session_id: Active session ID.
            task_id: Task ID from start_async_command.

        Returns:
            CommandResult with task_status, stdout, stderr when complete.
        """
        return self._invoke(session_id, "getTask", {"taskId": task_id})

    def stop_task(self, session_id: str, task_id: str) -> None:
        """Cancel an async command.

        Args:
            session_id: Active session ID.
            task_id: Task ID to cancel.
        """
        self._invoke(session_id, "stopTask", {"taskId": task_id})

    def _invoke(
        self, session_id: str, name: str, arguments: dict
    ) -> CommandResult:
        """Invoke a Code Interpreter tool and parse the stream response.

        Args:
            session_id: Active session ID.
            name: Tool name (executeCommand, executeCode, etc.).
            arguments: Tool arguments dict.

        Returns:
            Parsed CommandResult.

        Raises:
            RuntimeError: On AWS API errors with actionable messages.
        """
        try:
            response = self.client.invoke_code_interpreter(
                codeInterpreterIdentifier=self.ci_identifier,
                sessionId=session_id,
                name=name,
                arguments=arguments,
            )
            return self._parse_stream(response)
        except ClientError as e:
            self._handle_client_error(e)

    def _parse_stream(self, response) -> CommandResult:
        """Parse streaming response from invoke_code_interpreter.

        Iterates the event stream and extracts:
        - structuredContent: stdout, stderr, exitCode, executionTime, taskId, taskStatus
        - content items: text output from executeCode
        - isError flag
        """
        stdout = ""
        stderr = ""
        exit_code = None
        execution_time = None
        is_error = False
        task_id = None
        task_status = None
        content_text = ""

        for event in response.get("stream", []):
            if "result" in event:
                result = event["result"]
                is_error = result.get("isError", False)

                # Extract structured content (executeCommand, startCommandExecution, getTask)
                sc = result.get("structuredContent", {})
                if sc:
                    stdout = sc.get("stdout", stdout)
                    stderr = sc.get("stderr", stderr)
                    if "exitCode" in sc:
                        exit_code = sc["exitCode"]
                    if "executionTime" in sc:
                        execution_time = sc["executionTime"]
                    if "taskId" in sc:
                        task_id = sc["taskId"]
                    if "taskStatus" in sc:
                        task_status = sc["taskStatus"]

                # Extract text content (executeCode, file ops)
                for item in result.get("content", []):
                    if item.get("type") == "text":
                        content_text += item.get("text", "")

        return CommandResult(
            stdout=stdout,
            stderr=stderr,
            exit_code=exit_code,
            execution_time=execution_time,
            is_error=is_error,
            task_id=task_id,
            task_status=task_status,
            content_text=content_text,
        )

    def _handle_client_error(self, error: ClientError) -> None:
        """Convert AWS ClientError to RuntimeError with actionable message."""
        error_code = error.response["Error"]["Code"]
        error_message = error.response["Error"]["Message"]

        if error_code == "AccessDeniedException":
            raise RuntimeError(
                "Access denied. Ensure your IAM policy allows "
                "bedrock-agentcore actions (invoke_code_interpreter, "
                "start/stop_code_interpreter_session)."
            ) from error
        elif error_code == "ValidationException":
            raise RuntimeError(
                f"Validation error: {error_message}. "
                "Check session ID format and Code Interpreter identifier."
            ) from error
        elif error_code == "ThrottlingException":
            raise RuntimeError(
                "Request throttled. The adaptive retry policy has been "
                "exhausted. Try again shortly."
            ) from error
        elif error_code == "ResourceNotFoundException":
            raise RuntimeError(
                f"Resource not found: {error_message}. "
                "The session may have expired. Try creating a new session."
            ) from error
        elif error_code == "ConflictException":
            raise RuntimeError(
                f"Conflict: {error_message}. "
                "The resource may be in a conflicting state."
            ) from error
        else:
            raise RuntimeError(
                f"AWS API error ({error_code}): {error_message}"
            ) from error
