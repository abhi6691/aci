"""AWS client manager for boto3 session, bedrock-agent-runtime client, and credential validation."""

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, NoCredentialsError, ProfileNotFound


class AWSClient:
    """Manages AWS boto3 session and bedrock-agent-runtime client with lazy initialization.

    Creates a boto3 session with the configured profile and region on first access,
    and a bedrock-agent-runtime client with adaptive retry configuration. Provides
    credential validation via STS get_caller_identity.
    """

    def __init__(self, region: str, profile: str) -> None:
        self.region = region
        self.profile = profile
        self._session = None
        self._client = None

    @property
    def session(self) -> boto3.Session:
        """Lazy-create and return a boto3 Session with configured profile and region."""
        if self._session is None:
            try:
                self._session = boto3.Session(
                    profile_name=self.profile,
                    region_name=self.region,
                )
            except ProfileNotFound:
                raise RuntimeError(
                    f"AWS profile '{self.profile}' not found. "
                    f"Check ~/.aws/credentials or run "
                    f"'aws configure --profile {self.profile}'."
                )
            except Exception as e:
                raise RuntimeError(f"Failed to create AWS session: {e}")
        return self._session

    @property
    def bedrock_agent_runtime(self):
        """Get or create bedrock-agent-runtime client with adaptive retry config."""
        if self._client is None:
            config = Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
                connect_timeout=60,
                read_timeout=120,
            )
            try:
                self._client = self.session.client(
                    "bedrock-agent-runtime",
                    config=config,
                )
            except NoCredentialsError as e:
                raise RuntimeError(
                    "AWS credentials not found. Configure using one of:\n"
                    "  1. Run 'aws configure'\n"
                    "  2. Set AWS_PROFILE environment variable\n"
                    "  3. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY\n"
                    "  4. Use IAM role (if running on EC2/ECS/Lambda)\n"
                    "  5. Use 'aws sso login --profile PROFILE'"
                ) from e
        return self._client

    def test_credentials(self) -> bool:
        """Test if AWS credentials are valid via STS get_caller_identity.

        Returns True if credentials are valid, False otherwise.
        """
        try:
            self.session.client("sts").get_caller_identity()
            return True
        except (ClientError, NoCredentialsError):
            return False

    def get_caller_identity(self) -> dict:
        """Get the caller identity from STS.

        Returns the response dict containing Account, Arn, and UserId.
        Lets exceptions propagate to the caller.
        """
        return self.session.client("sts").get_caller_identity()
