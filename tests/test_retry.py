"""Unit tests for the retry_on_transient decorator with exponential backoff."""

from unittest.mock import MagicMock, call, patch

import pytest
from botocore.exceptions import ClientError

from ci_shell.retry import retry_on_transient, DEFAULT_MAX_RETRIES


def make_client_error(code, message="test", status_code=400):
    """Create a botocore ClientError with the given code, message, and HTTP status."""
    return ClientError(
        {
            "Error": {"Code": code, "Message": message},
            "ResponseMetadata": {"HTTPStatusCode": status_code},
        },
        "test_operation",
    )


class TestRetryOnTransient:
    """Tests for retry_on_transient decorator behavior."""

    @patch("ci_shell.retry.time.sleep")
    def test_no_retry_on_success(self, mock_sleep):
        """Function succeeds first try, called exactly once."""
        mock_fn = MagicMock(return_value="ok")
        decorated = retry_on_transient()(mock_fn)

        result = decorated()

        assert result == "ok"
        mock_fn.assert_called_once()
        mock_sleep.assert_not_called()

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_retry_on_throttling(self, mock_echo, mock_sleep):
        """ThrottlingException triggers retries, succeeds on third call."""
        throttle_error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=[throttle_error, throttle_error, "success"])
        decorated = retry_on_transient()(mock_fn)

        result = decorated()

        assert result == "success"
        assert mock_fn.call_count == 3

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_retry_on_429_status_code(self, mock_echo, mock_sleep):
        """HTTP 429 status code triggers retry even with non-throttling error code."""
        error_429 = make_client_error("TooManyRequestsException", status_code=429)
        mock_fn = MagicMock(side_effect=[error_429, "done"])
        decorated = retry_on_transient()(mock_fn)

        result = decorated()

        assert result == "done"
        assert mock_fn.call_count == 2

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_retry_on_5xx(self, mock_echo, mock_sleep):
        """HTTP 500, 502, 503 all trigger retries."""
        for status in (500, 502, 503):
            mock_fn = MagicMock(
                side_effect=[make_client_error("InternalError", status_code=status), "ok"]
            )
            decorated = retry_on_transient()(mock_fn)

            result = decorated()
            assert result == "ok", f"HTTP {status} should trigger retry"
            assert mock_fn.call_count == 2

    @patch("ci_shell.retry.time.sleep")
    def test_no_retry_on_4xx(self, mock_sleep):
        """HTTP 400, 403, 404 are NOT retried (raised immediately)."""
        for status in (400, 403, 404):
            error = make_client_error("SomeError", status_code=status)
            mock_fn = MagicMock(side_effect=error)
            decorated = retry_on_transient()(mock_fn)

            with pytest.raises(ClientError):
                decorated()
            mock_fn.assert_called_once()
            mock_sleep.assert_not_called()

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_exhausted_retries_raises(self, mock_echo, mock_sleep):
        """After max retries, the original exception is raised."""
        error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=error)
        decorated = retry_on_transient(max_retries=2)(mock_fn)

        with pytest.raises(ClientError) as exc_info:
            decorated()

        assert exc_info.value.response["Error"]["Code"] == "ThrottlingException"
        # Initial attempt + 2 retries = 3 calls
        assert mock_fn.call_count == 3

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_exponential_backoff_timing(self, mock_echo, mock_sleep):
        """Verify delays are 1s, 2s, 4s with default base_delay=1.0."""
        error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=error)
        decorated = retry_on_transient(max_retries=3)(mock_fn)

        with pytest.raises(ClientError):
            decorated()

        # 3 retries: delays are base_delay * 2^0, base_delay * 2^1, base_delay * 2^2
        assert mock_sleep.call_args_list == [call(1.0), call(2.0), call(4.0)]

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_retry_stderr_messages(self, mock_echo, mock_sleep):
        """Retry messages show 'Retrying... (attempt X/Y)' on stderr."""
        error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=[error, error, "ok"])
        decorated = retry_on_transient(max_retries=3)(mock_fn)

        decorated()

        # Two retries: attempt 2/4 and 3/4 (max_retries+1 total attempts)
        assert mock_echo.call_count == 2
        mock_echo.assert_any_call("Retrying... (attempt 2/4)", err=True)
        mock_echo.assert_any_call("Retrying... (attempt 3/4)", err=True)

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_custom_max_retries(self, mock_echo, mock_sleep):
        """Decorator with max_retries=1 retries only once."""
        error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=error)
        decorated = retry_on_transient(max_retries=1)(mock_fn)

        with pytest.raises(ClientError):
            decorated()

        # 1 initial + 1 retry = 2 calls
        assert mock_fn.call_count == 2
        assert mock_sleep.call_count == 1

    @patch("ci_shell.retry.time.sleep")
    @patch("ci_shell.retry.click.echo")
    def test_custom_base_delay(self, mock_echo, mock_sleep):
        """Decorator with base_delay=0.5 uses 0.5s, 1s, 2s."""
        error = make_client_error("ThrottlingException", status_code=429)
        mock_fn = MagicMock(side_effect=error)
        decorated = retry_on_transient(max_retries=3, base_delay=0.5)(mock_fn)

        with pytest.raises(ClientError):
            decorated()

        assert mock_sleep.call_args_list == [call(0.5), call(1.0), call(2.0)]
