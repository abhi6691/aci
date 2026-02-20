"""Error classification and user-friendly message translation for AWS errors.

Translates botocore exceptions into typed CIShellError subclasses with
actionable messages and appropriate exit codes.
"""

from botocore.exceptions import (
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    NoCredentialsError,
    ProfileNotFound,
    ReadTimeoutError,
)


class CIShellError(RuntimeError):
    """Base exception for ci-shell with user-facing message and exit code.

    Extends RuntimeError so existing ``except RuntimeError`` handlers
    continue to work without modification.
    """

    def __init__(self, message: str, exit_code: int = 2):
        super().__init__(message)
        self.exit_code = exit_code


class SessionExpiredError(CIShellError):
    """Session has expired or was not found."""

    def __init__(self, session_id: str = ""):
        super().__init__(
            "Session expired. Creating new session...",
            exit_code=0,  # Not a user error -- will auto-recover
        )
        self.session_id = session_id


class CredentialError(CIShellError):
    """AWS credentials not found or invalid."""

    def __init__(self, detail: str = ""):
        message = (
            "AWS credentials not found. Configure using one of:\n"
            "  1. Run 'aws configure'\n"
            "  2. Set AWS_PROFILE environment variable\n"
            "  3. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY\n"
            "  4. Use IAM role (if running on EC2/ECS/Lambda)\n"
            "  5. Use 'aws sso login --profile PROFILE'"
        )
        if detail:
            message = f"{detail}\n\n{message}"
        super().__init__(message, exit_code=2)


class NetworkError(CIShellError):
    """Network connectivity failure."""

    def __init__(self, detail: str = ""):
        message = "Connection failed. Check your network and try again."
        if detail:
            message = f"{message}\n  Detail: {detail}"
        super().__init__(message, exit_code=2)


class AccessDeniedError(CIShellError):
    """IAM permissions insufficient."""

    def __init__(self):
        super().__init__(
            "Access denied. Ensure your IAM policy allows "
            "bedrock-agentcore actions (invoke_code_interpreter, "
            "start/stop_code_interpreter_session).",
            exit_code=2,
        )


def classify_aws_error(error):
    """Classify a botocore exception into a CIShellError subclass.

    Returns a CIShellError instance. Callers should ``raise`` the result.
    Handles NoCredentialsError, ProfileNotFound, connection errors,
    timeouts, and all ClientError codes.
    """
    if isinstance(error, NoCredentialsError):
        return CredentialError()
    if isinstance(error, ProfileNotFound):
        return CredentialError(f"AWS profile not found: {error}")
    if isinstance(error, (EndpointConnectionError, ConnectTimeoutError)):
        return NetworkError(str(error))
    if isinstance(error, ReadTimeoutError):
        return NetworkError("Request timed out")
    if isinstance(error, ClientError):
        code = error.response["Error"]["Code"]
        msg = error.response["Error"]["Message"]
        if code == "AccessDeniedException":
            return AccessDeniedError()
        if code == "ResourceNotFoundException":
            if "session" in msg.lower():
                return SessionExpiredError()
            return CIShellError(f"Resource not found: {msg}")
        if code == "ValidationException":
            return CIShellError(
                f"Validation error: {msg}. Check session ID and CI identifier.",
                exit_code=1,
            )
        if code == "ConflictException":
            return CIShellError(f"Conflict: {msg}")
        return CIShellError(f"AWS API error ({code}): {msg}")
    return CIShellError(f"Unexpected error: {error}")
