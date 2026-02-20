"""Retry decorator with exponential backoff for transient AWS errors."""

import time
from functools import wraps

import click
from botocore.exceptions import ClientError

# Default configuration
DEFAULT_MAX_RETRIES = 3
DEFAULT_BASE_DELAY = 1.0  # seconds


def retry_on_transient(max_retries=DEFAULT_MAX_RETRIES, base_delay=DEFAULT_BASE_DELAY):
    """Decorator that retries on transient AWS errors (429, 5xx).

    Exponential backoff: base_delay * 2^attempt (1s, 2s, 4s).
    Logs retry attempts to stderr via click.echo.
    Does NOT retry on 4xx (except 429) or network errors.

    Args:
        max_retries: Maximum number of retry attempts (default 3).
        base_delay: Base delay in seconds for exponential backoff (default 1.0).
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    error_code = e.response["Error"]["Code"]
                    status_code = e.response.get(
                        "ResponseMetadata", {}
                    ).get("HTTPStatusCode", 0)

                    # Retry on throttling (429) or server errors (5xx)
                    is_throttle = (
                        error_code == "ThrottlingException" or status_code == 429
                    )
                    is_server_error = 500 <= status_code < 600

                    if (is_throttle or is_server_error) and attempt < max_retries:
                        delay = base_delay * (2 ** attempt)
                        click.echo(
                            f"Retrying... (attempt {attempt + 2}/{max_retries + 1})",
                            err=True,
                        )
                        time.sleep(delay)
                        last_exception = e
                        continue
                    raise  # Non-retryable or exhausted retries
            raise last_exception  # Safety fallback

        return wrapper

    return decorator
