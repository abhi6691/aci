"""AgentCore Code Interpreter client with direct invoke_code_interpreter API."""

import boto3
from botocore.config import Config
from botocore.exceptions import (
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    NoCredentialsError,
    ProfileNotFound,
)
from dataclasses import dataclass
from typing import Optional

from .errors import (
    CredentialError,
    NetworkError,
    classify_aws_error,
)
from .retry import retry_on_transient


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
        endpoint_url: Optional[str] = None,
    ) -> None:
        self.region = region
        self.profile = profile
        self.ci_identifier = ci_identifier
        self.endpoint_url = endpoint_url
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
                    endpoint_url=self.endpoint_url or f"https://bedrock-agentcore.{self.region}.amazonaws.com",
                )
            except ProfileNotFound as e:
                raise CredentialError(
                    f"AWS profile '{self.profile}' not found"
                ) from e
            except NoCredentialsError as e:
                raise CredentialError() from e
            except (EndpointConnectionError, ConnectTimeoutError) as e:
                raise NetworkError(str(e)) from e
        return self._client

    @retry_on_transient()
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
            if self._is_retryable(e):
                raise
            self._handle_client_error(e)

    @retry_on_transient()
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
            if self._is_retryable(e):
                raise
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

    @retry_on_transient()
    def _invoke(
        self, session_id: str, name: str, arguments: dict
    ) -> CommandResult:
        """Invoke a Code Interpreter tool and parse the stream response.

        Retries automatically on transient errors (429, 5xx) with exponential
        backoff. Non-retryable errors are translated to typed CIShellError
        subclasses via classify_aws_error.

        Args:
            session_id: Active session ID.
            name: Tool name (executeCommand, executeCode, etc.).
            arguments: Tool arguments dict.

        Returns:
            Parsed CommandResult.

        Raises:
            CIShellError: On AWS API errors with actionable messages.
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
            # Let retryable errors (throttling, 5xx) propagate to the
            # @retry_on_transient decorator for automatic retry.
            if self._is_retryable(e):
                raise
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

    @staticmethod
    def _is_retryable(error: ClientError) -> bool:
        """Check if a ClientError is retryable (throttling or server error)."""
        error_code = error.response["Error"]["Code"]
        status_code = error.response.get(
            "ResponseMetadata", {}
        ).get("HTTPStatusCode", 0)
        is_throttle = (
            error_code == "ThrottlingException" or status_code == 429
        )
        is_server_error = 500 <= status_code < 600
        return is_throttle or is_server_error

    def _handle_client_error(self, error: ClientError) -> None:
        """Convert AWS ClientError to a typed CIShellError via classify_aws_error."""
        raise classify_aws_error(error) from error
