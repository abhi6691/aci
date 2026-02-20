"""Unit tests for AgentCoreClient stream parsing, error handling, and method dispatch."""

from unittest.mock import MagicMock, patch, PropertyMock

import pytest
from botocore.exceptions import ClientError

from ci_shell.agentcore import AgentCoreClient, CommandResult
from ci_shell.errors import (
    AccessDeniedError,
    CIShellError,
    CredentialError,
    NetworkError,
    SessionExpiredError,
)


def _mock_stream(*events):
    """Create a mock response with stream containing given events."""
    return {"stream": iter(events)}


def _make_client_error(code: str, message: str = "test error") -> ClientError:
    """Create a botocore ClientError with the given code and message."""
    return ClientError(
        {"Error": {"Code": code, "Message": message}},
        "TestOperation",
    )


class TestCommandResultDefaults:
    """Tests for CommandResult default values."""

    def test_default_values(self):
        """CommandResult has sensible defaults for all fields."""
        r = CommandResult()
        assert r.stdout == ""
        assert r.stderr == ""
        assert r.exit_code is None
        assert r.execution_time is None
        assert r.is_error is False
        assert r.task_id is None
        assert r.task_status is None
        assert r.content_text == ""


class TestStreamParsing:
    """Tests for AgentCoreClient._parse_stream."""

    def _make_client(self):
        """Create an AgentCoreClient with a mocked boto3 client."""
        with patch.object(AgentCoreClient, "client", new_callable=PropertyMock) as mock_prop:
            client = AgentCoreClient(region="us-west-2", profile="test")
            mock_prop.return_value = MagicMock()
            return client

    def test_parse_executeCommand_stdout_stderr_exitcode(self):
        """Parse executeCommand response with stdout, stderr, and exitCode."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "structuredContent": {
                    "stdout": "hello\n",
                    "stderr": "warning\n",
                    "exitCode": 0,
                    "executionTime": 0.5,
                },
                "isError": False,
            }
        })
        result = client._parse_stream(response)
        assert result.stdout == "hello\n"
        assert result.stderr == "warning\n"
        assert result.exit_code == 0
        assert result.execution_time == 0.5
        assert result.is_error is False

    def test_parse_executeCommand_error(self):
        """Parse executeCommand response with isError=True."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "structuredContent": {
                    "stdout": "",
                    "stderr": "command not found",
                    "exitCode": 127,
                },
                "isError": True,
            }
        })
        result = client._parse_stream(response)
        assert result.is_error is True
        assert result.stderr == "command not found"
        assert result.exit_code == 127

    def test_parse_executeCode_text_content(self):
        """Parse executeCode response with text content items."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "content": [
                    {"type": "text", "text": "42\n"},
                ],
                "isError": False,
            }
        })
        result = client._parse_stream(response)
        assert result.content_text == "42\n"
        assert result.is_error is False

    def test_parse_startCommandExecution_taskId(self):
        """Parse startCommandExecution response with taskId and taskStatus."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "structuredContent": {
                    "taskId": "abc123",
                    "taskStatus": "running",
                },
                "isError": False,
            }
        })
        result = client._parse_stream(response)
        assert result.task_id == "abc123"
        assert result.task_status == "running"

    def test_parse_getTask_completed(self):
        """Parse getTask response with completed status and stdout."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "structuredContent": {
                    "taskId": "abc123",
                    "taskStatus": "completed",
                    "stdout": "done\n",
                    "stderr": "",
                    "exitCode": 0,
                },
                "isError": False,
            }
        })
        result = client._parse_stream(response)
        assert result.task_status == "completed"
        assert result.stdout == "done\n"
        assert result.exit_code == 0

    def test_parse_empty_stream(self):
        """Empty stream returns default CommandResult."""
        client = self._make_client()
        response = _mock_stream()  # No events
        result = client._parse_stream(response)
        assert result.stdout == ""
        assert result.stderr == ""
        assert result.exit_code is None
        assert result.is_error is False
        assert result.task_id is None

    def test_parse_multiple_content_items(self):
        """Multiple text content items are concatenated."""
        client = self._make_client()
        response = _mock_stream({
            "result": {
                "content": [
                    {"type": "text", "text": "line1\n"},
                    {"type": "text", "text": "line2\n"},
                ],
                "isError": False,
            }
        })
        result = client._parse_stream(response)
        assert result.content_text == "line1\nline2\n"


class TestErrorHandling:
    """Tests for AgentCoreClient._handle_client_error using classify_aws_error."""

    def _make_client(self):
        """Create an AgentCoreClient for error handling tests."""
        return AgentCoreClient(region="us-west-2", profile="test")

    def test_access_denied_raises_typed_error(self):
        """AccessDeniedException raises AccessDeniedError with actionable message."""
        client = self._make_client()
        error = _make_client_error("AccessDeniedException", "User is not authorized")
        with pytest.raises(AccessDeniedError, match="Access denied"):
            client._handle_client_error(error)

    def test_access_denied_is_runtime_error(self):
        """AccessDeniedError is also a RuntimeError for backward compat."""
        client = self._make_client()
        error = _make_client_error("AccessDeniedException", "User is not authorized")
        with pytest.raises(RuntimeError, match="Access denied"):
            client._handle_client_error(error)

    def test_validation_error(self):
        """ValidationException raises CIShellError with details."""
        client = self._make_client()
        error = _make_client_error("ValidationException", "Invalid session ID")
        with pytest.raises(CIShellError, match="Validation error"):
            client._handle_client_error(error)

    def test_validation_error_exit_code(self):
        """ValidationException has exit code 1 (user error)."""
        client = self._make_client()
        error = _make_client_error("ValidationException", "Invalid session ID")
        with pytest.raises(CIShellError) as exc_info:
            client._handle_client_error(error)
        assert exc_info.value.exit_code == 1

    def test_throttling_error(self):
        """ThrottlingException produces CIShellError (retry decorator handles retries)."""
        client = self._make_client()
        error = _make_client_error("ThrottlingException", "Rate exceeded")
        with pytest.raises(CIShellError, match="AWS API error.*ThrottlingException"):
            client._handle_client_error(error)

    def test_resource_not_found_session_raises_session_expired(self):
        """ResourceNotFoundException with session context raises SessionExpiredError."""
        client = self._make_client()
        error = _make_client_error("ResourceNotFoundException", "Session not found")
        with pytest.raises(SessionExpiredError, match="Session expired"):
            client._handle_client_error(error)

    def test_session_expired_exit_code_zero(self):
        """SessionExpiredError has exit code 0 (auto-recoverable)."""
        client = self._make_client()
        error = _make_client_error("ResourceNotFoundException", "Session not found")
        with pytest.raises(SessionExpiredError) as exc_info:
            client._handle_client_error(error)
        assert exc_info.value.exit_code == 0

    def test_resource_not_found_non_session(self):
        """ResourceNotFoundException without session context raises CIShellError."""
        client = self._make_client()
        error = _make_client_error("ResourceNotFoundException", "Identifier not found")
        with pytest.raises(CIShellError, match="Resource not found"):
            client._handle_client_error(error)

    def test_conflict_error(self):
        """ConflictException raises CIShellError."""
        client = self._make_client()
        error = _make_client_error("ConflictException", "Session already exists")
        with pytest.raises(CIShellError, match="Conflict"):
            client._handle_client_error(error)

    def test_generic_error(self):
        """Unknown error code produces generic CIShellError."""
        client = self._make_client()
        error = _make_client_error("InternalServerError", "Something broke")
        with pytest.raises(CIShellError, match="AWS API error.*InternalServerError"):
            client._handle_client_error(error)

    def test_all_errors_are_runtime_errors(self):
        """All CIShellError subclasses are also RuntimeError for backward compat."""
        client = self._make_client()
        error = _make_client_error("ConflictException", "test")
        with pytest.raises(RuntimeError):
            client._handle_client_error(error)


class TestSessionManagement:
    """Tests for AgentCoreClient session start/stop methods."""

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_start_session_returns_id(self, mock_client_prop):
        """start_session returns the server-generated session ID."""
        mock_boto = MagicMock()
        mock_boto.start_code_interpreter_session.return_value = {
            "sessionId": "srv-session-abc123"
        }
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        session_id = client.start_session("test-session", timeout_seconds=3600)

        assert session_id == "srv-session-abc123"
        mock_boto.start_code_interpreter_session.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            name="test-session",
            sessionTimeoutSeconds=3600,
        )

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_stop_session_calls_api(self, mock_client_prop):
        """stop_session calls stop_code_interpreter_session with correct params."""
        mock_boto = MagicMock()
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        client.stop_session("srv-session-abc123")

        mock_boto.stop_code_interpreter_session.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="srv-session-abc123",
        )


class TestMethodDispatch:
    """Tests for AgentCoreClient method calls mapping to invoke_code_interpreter."""

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_execute_command_calls_invoke(self, mock_client_prop):
        """execute_command calls invoke_code_interpreter with name=executeCommand."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.return_value = _mock_stream({
            "result": {"structuredContent": {"stdout": "ok"}, "isError": False}
        })
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        result = client.execute_command("sess-123", "ls -la")

        mock_boto.invoke_code_interpreter.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="sess-123",
            name="executeCommand",
            arguments={"command": "ls -la"},
        )
        assert result.stdout == "ok"

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_execute_code_calls_invoke(self, mock_client_prop):
        """execute_code calls invoke_code_interpreter with name=executeCode."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.return_value = _mock_stream({
            "result": {"content": [{"type": "text", "text": "42"}], "isError": False}
        })
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        result = client.execute_code("sess-123", "print(42)")

        mock_boto.invoke_code_interpreter.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="sess-123",
            name="executeCode",
            arguments={"language": "python", "code": "print(42)"},
        )
        assert result.content_text == "42"

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_start_async_calls_invoke(self, mock_client_prop):
        """start_async_command calls invoke with name=startCommandExecution."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.return_value = _mock_stream({
            "result": {
                "structuredContent": {"taskId": "task-xyz", "taskStatus": "running"},
                "isError": False,
            }
        })
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        task_id = client.start_async_command("sess-123", "sleep 10")

        assert task_id == "task-xyz"
        mock_boto.invoke_code_interpreter.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="sess-123",
            name="startCommandExecution",
            arguments={"command": "sleep 10"},
        )

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_get_task_calls_invoke(self, mock_client_prop):
        """get_task calls invoke with name=getTask and taskId."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.return_value = _mock_stream({
            "result": {
                "structuredContent": {
                    "taskId": "task-xyz",
                    "taskStatus": "completed",
                    "stdout": "done",
                },
                "isError": False,
            }
        })
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        result = client.get_task("sess-123", "task-xyz")

        assert result.task_status == "completed"
        assert result.stdout == "done"
        mock_boto.invoke_code_interpreter.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="sess-123",
            name="getTask",
            arguments={"taskId": "task-xyz"},
        )

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_stop_task_calls_invoke(self, mock_client_prop):
        """stop_task calls invoke with name=stopTask and taskId."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.return_value = _mock_stream({
            "result": {"isError": False}
        })
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        client.stop_task("sess-123", "task-xyz")

        mock_boto.invoke_code_interpreter.assert_called_once_with(
            codeInterpreterIdentifier="aws.codeinterpreter.v1",
            sessionId="sess-123",
            name="stopTask",
            arguments={"taskId": "task-xyz"},
        )

    @patch.object(AgentCoreClient, "client", new_callable=PropertyMock)
    def test_invoke_handles_client_error(self, mock_client_prop):
        """_invoke raises RuntimeError on ClientError."""
        mock_boto = MagicMock()
        mock_boto.invoke_code_interpreter.side_effect = _make_client_error(
            "AccessDeniedException", "Forbidden"
        )
        mock_client_prop.return_value = mock_boto

        client = AgentCoreClient(region="us-west-2", profile="test")
        with pytest.raises(RuntimeError, match="Access denied"):
            client.execute_command("sess-123", "ls")
