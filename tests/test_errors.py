"""Unit tests for error classification and CIShellError hierarchy."""

import pytest
from botocore.exceptions import (
    ClientError,
    ConnectTimeoutError,
    EndpointConnectionError,
    NoCredentialsError,
    ProfileNotFound,
    ReadTimeoutError,
)

from ci_shell.errors import (
    AccessDeniedError,
    CIShellError,
    CredentialError,
    NetworkError,
    SessionExpiredError,
    classify_aws_error,
)


def make_client_error(code, message="test error", status_code=400):
    """Create a botocore ClientError with the given code and message."""
    return ClientError(
        {
            "Error": {"Code": code, "Message": message},
            "ResponseMetadata": {"HTTPStatusCode": status_code},
        },
        "test_operation",
    )


class TestClassifyAwsError:
    """Tests for classify_aws_error mapping botocore exceptions to typed errors."""

    def test_classify_no_credentials(self):
        """NoCredentialsError -> CredentialError with actionable message."""
        error = NoCredentialsError()
        result = classify_aws_error(error)
        assert isinstance(result, CredentialError)
        assert "aws configure" in str(result).lower()

    def test_classify_profile_not_found(self):
        """ProfileNotFound -> CredentialError mentioning profile name."""
        error = ProfileNotFound(profile="my-profile")
        result = classify_aws_error(error)
        assert isinstance(result, CredentialError)
        assert "my-profile" in str(result)

    def test_classify_endpoint_connection_error(self):
        """EndpointConnectionError -> NetworkError."""
        error = EndpointConnectionError(endpoint_url="https://example.com")
        result = classify_aws_error(error)
        assert isinstance(result, NetworkError)

    def test_classify_connect_timeout(self):
        """ConnectTimeoutError -> NetworkError."""
        error = ConnectTimeoutError(endpoint_url="https://example.com")
        result = classify_aws_error(error)
        assert isinstance(result, NetworkError)

    def test_classify_read_timeout(self):
        """ReadTimeoutError -> NetworkError with timeout message."""
        error = ReadTimeoutError(endpoint_url="https://example.com")
        result = classify_aws_error(error)
        assert isinstance(result, NetworkError)
        assert "timed out" in str(result).lower()

    def test_classify_access_denied(self):
        """AccessDeniedException ClientError -> AccessDeniedError."""
        error = make_client_error("AccessDeniedException", "User is not authorized")
        result = classify_aws_error(error)
        assert isinstance(result, AccessDeniedError)
        assert "Access denied" in str(result)

    def test_classify_resource_not_found_session(self):
        """ResourceNotFoundException with 'session' in message -> SessionExpiredError."""
        error = make_client_error("ResourceNotFoundException", "Session not found")
        result = classify_aws_error(error)
        assert isinstance(result, SessionExpiredError)

    def test_classify_resource_not_found_other(self):
        """ResourceNotFoundException without 'session' -> CIShellError."""
        error = make_client_error("ResourceNotFoundException", "Identifier not found")
        result = classify_aws_error(error)
        assert isinstance(result, CIShellError)
        assert not isinstance(result, SessionExpiredError)
        assert "Resource not found" in str(result)

    def test_classify_validation_exception(self):
        """ValidationException -> CIShellError with exit_code=1."""
        error = make_client_error("ValidationException", "Invalid input")
        result = classify_aws_error(error)
        assert isinstance(result, CIShellError)
        assert result.exit_code == 1
        assert "Validation error" in str(result)

    def test_classify_conflict(self):
        """ConflictException -> CIShellError."""
        error = make_client_error("ConflictException", "Session already exists")
        result = classify_aws_error(error)
        assert isinstance(result, CIShellError)
        assert "Conflict" in str(result)

    def test_classify_unknown_error(self):
        """Unknown ClientError code -> CIShellError with code in message."""
        error = make_client_error("SomeUnknownException", "Something weird")
        result = classify_aws_error(error)
        assert isinstance(result, CIShellError)
        assert "SomeUnknownException" in str(result)


class TestErrorMessages:
    """Tests for user-facing error messages and exit codes."""

    def test_credential_error_message_contains_actions(self):
        """CredentialError message mentions aws configure, AWS_PROFILE, and SSO."""
        error = CredentialError()
        msg = str(error)
        assert "aws configure" in msg
        assert "AWS_PROFILE" in msg
        assert "sso login" in msg

    def test_network_error_message(self):
        """NetworkError has 'Connection failed' message."""
        error = NetworkError()
        assert "Connection failed" in str(error)

    def test_session_expired_exit_code(self):
        """SessionExpiredError has exit_code=0 (auto-recoverable)."""
        error = SessionExpiredError()
        assert error.exit_code == 0

    def test_credential_error_exit_code(self):
        """CredentialError has exit_code=2."""
        error = CredentialError()
        assert error.exit_code == 2

    def test_network_error_exit_code(self):
        """NetworkError has exit_code=2."""
        error = NetworkError()
        assert error.exit_code == 2

    def test_access_denied_exit_code(self):
        """AccessDeniedError has exit_code=2."""
        error = AccessDeniedError()
        assert error.exit_code == 2

    def test_ci_shell_error_default_exit_code(self):
        """CIShellError defaults to exit_code=2."""
        error = CIShellError("test")
        assert error.exit_code == 2


class TestErrorHierarchy:
    """Tests for the CIShellError class hierarchy and RuntimeError compatibility."""

    def test_all_errors_are_runtime_error(self):
        """All CIShellError subclasses are also RuntimeError for backward compat."""
        assert issubclass(CIShellError, RuntimeError)
        assert issubclass(SessionExpiredError, RuntimeError)
        assert issubclass(CredentialError, RuntimeError)
        assert issubclass(NetworkError, RuntimeError)
        assert issubclass(AccessDeniedError, RuntimeError)

    def test_session_expired_is_ci_shell_error(self):
        """SessionExpiredError is a subclass of CIShellError."""
        assert issubclass(SessionExpiredError, CIShellError)

    def test_credential_error_detail(self):
        """CredentialError with detail prepends detail to standard message."""
        error = CredentialError("Profile 'dev' not found")
        msg = str(error)
        assert msg.startswith("Profile 'dev' not found")
        assert "aws configure" in msg

    def test_network_error_detail(self):
        """NetworkError with detail appends detail to standard message."""
        error = NetworkError("DNS resolution failed")
        msg = str(error)
        assert "Connection failed" in msg
        assert "DNS resolution failed" in msg
