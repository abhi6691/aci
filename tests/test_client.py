"""Tests for AWSClient session, client creation, and credential validation."""

from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound

from ci_shell.client import AWSClient


class TestAWSClientSession:
    """Tests for boto3 session creation."""

    @patch("ci_shell.client.boto3.Session")
    def test_session_created_with_profile_and_region(self, mock_session_cls):
        """Session is created with the configured profile and region."""
        client = AWSClient(region="us-west-2", profile="myprofile")
        _ = client.session

        mock_session_cls.assert_called_once_with(
            profile_name="myprofile",
            region_name="us-west-2",
        )

    @patch("ci_shell.client.boto3.Session")
    def test_invalid_profile_raises_readable_error(self, mock_session_cls):
        """ProfileNotFound raises RuntimeError with actionable message."""
        mock_session_cls.side_effect = ProfileNotFound(profile="bad")

        client = AWSClient(region="us-west-2", profile="bad")
        with pytest.raises(RuntimeError, match="not found"):
            _ = client.session

    @patch("ci_shell.client.boto3.Session")
    def test_lazy_initialization(self, mock_session_cls):
        """Creating AWSClient does NOT create a boto3 session."""
        _ = AWSClient(region="us-west-2", profile="default")
        mock_session_cls.assert_not_called()


class TestAWSClientBedrockRuntime:
    """Tests for bedrock-agent-runtime client creation."""

    @patch("ci_shell.client.boto3.Session")
    def test_bedrock_client_uses_correct_service(self, mock_session_cls):
        """Client is created for 'bedrock-agent-runtime' service."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        client = AWSClient(region="us-west-2", profile="default")
        _ = client.bedrock_agent_runtime

        # session.client() should have been called with 'bedrock-agent-runtime'
        mock_session.client.assert_called_once()
        args, kwargs = mock_session.client.call_args
        assert args[0] == "bedrock-agent-runtime"

    @patch("ci_shell.client.boto3.Session")
    def test_bedrock_client_has_retry_config(self, mock_session_cls):
        """Client uses adaptive retry with max_attempts=3."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        client = AWSClient(region="us-west-2", profile="default")
        _ = client.bedrock_agent_runtime

        _, kwargs = mock_session.client.call_args
        config = kwargs["config"]
        assert config.retries["max_attempts"] == 3
        assert config.retries["mode"] == "adaptive"

    @patch("ci_shell.client.boto3.Session")
    def test_missing_credentials_raises_readable_error(self, mock_session_cls):
        """NoCredentialsError raises RuntimeError with actionable message."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_session.client.side_effect = NoCredentialsError()

        client = AWSClient(region="us-west-2", profile="default")
        with pytest.raises(RuntimeError, match="AWS credentials not found"):
            _ = client.bedrock_agent_runtime


class TestAWSClientCredentialValidation:
    """Tests for credential testing via STS."""

    @patch("ci_shell.client.boto3.Session")
    def test_test_credentials_true_on_success(self, mock_session_cls):
        """test_credentials() returns True when STS call succeeds."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_sts = MagicMock()
        mock_sts.get_caller_identity.return_value = {"Account": "123456789012"}
        mock_session.client.return_value = mock_sts

        client = AWSClient(region="us-west-2", profile="default")
        assert client.test_credentials() is True

    @patch("ci_shell.client.boto3.Session")
    def test_test_credentials_false_on_no_creds(self, mock_session_cls):
        """test_credentials() returns False when credentials are missing."""
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        mock_sts = MagicMock()
        mock_sts.get_caller_identity.side_effect = NoCredentialsError()
        mock_session.client.return_value = mock_sts

        client = AWSClient(region="us-west-2", profile="default")
        assert client.test_credentials() is False
