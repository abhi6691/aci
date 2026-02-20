"""Configuration management with 3-layer precedence: config file < env vars < CLI flags."""

import json
import os
from pathlib import Path
from typing import Any, Optional


def get_config_dir() -> Path:
    """Get XDG-compliant config directory for aci."""
    xdg_config_home = os.getenv("XDG_CONFIG_HOME")
    if xdg_config_home:
        config_dir = Path(xdg_config_home) / "aci"
    else:
        config_dir = Path.home() / ".config" / "aci"

    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_data_dir() -> Path:
    """Get XDG-compliant data directory for aci."""
    xdg_data_home = os.getenv("XDG_DATA_HOME")
    if xdg_data_home:
        data_dir = Path(xdg_data_home) / "aci"
    else:
        data_dir = Path.home() / ".local" / "share" / "aci"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


class ConfigManager:
    """Manages configuration with proper precedence.

    Precedence order (highest to lowest):
        1. CLI arguments (passed to constructor)
        2. Environment variables (ACI_CI_ID, AWS_REGION, AWS_PROFILE)
        3. Config file (~/.config/aci/config.json or custom path)
        4. Defaults (region=us-west-2, profile=default, ci_id=None)
    """

    DEFAULT_REGION = "us-west-2"
    DEFAULT_PROFILE = "default"

    def __init__(
        self,
        config_path: Optional[Path] = None,
        ci_id: Optional[str] = None,
        region: Optional[str] = None,
        profile: Optional[str] = None,
    ):
        # Resolve config file path
        self.config_path = config_path or (get_config_dir() / "config.json")

        # 1. Load from config file (lowest precedence)
        self._config = self._load_config_file()

        # 2. Override with environment variables (middle precedence)
        self._apply_env_overrides()

        # 3. Override with CLI arguments (highest precedence)
        if ci_id is not None:
            self._config["ci_id"] = ci_id
        if region is not None:
            self._config["region"] = region
        if profile is not None:
            self._config["profile"] = profile

        # 4. If ci_id looks like an ARN, extract region from it
        self._apply_arn_region()

    def _load_config_file(self) -> dict:
        """Load configuration from JSON file.

        Returns defaults if file does not exist. Raises RuntimeError on
        parse or I/O errors.
        """
        if not self.config_path.exists():
            return {
                "ci_id": None,
                "region": self.DEFAULT_REGION,
                "profile": self.DEFAULT_PROFILE,
            }

        try:
            with open(self.config_path, "r") as f:
                config = json.load(f)
                config.setdefault("region", self.DEFAULT_REGION)
                config.setdefault("profile", self.DEFAULT_PROFILE)
                return config
        except (json.JSONDecodeError, IOError) as e:
            raise RuntimeError(f"Failed to load config from {self.config_path}: {e}")

    def _apply_env_overrides(self) -> None:
        """Apply environment variable overrides to configuration."""
        if env_ci_id := os.getenv("ACI_CI_ID"):
            self._config["ci_id"] = env_ci_id
        if env_region := os.getenv("AWS_REGION"):
            self._config["region"] = env_region
        if env_profile := os.getenv("AWS_PROFILE"):
            self._config["profile"] = env_profile
        if env_endpoint := os.getenv("ACI_ENDPOINT_URL"):
            self._config["endpoint_url"] = env_endpoint

    def _apply_arn_region(self) -> None:
        """If ci_id is an ARN, extract and use its region (unless region was explicitly set)."""
        ci_id = self._config.get("ci_id")
        if not ci_id or not ci_id.startswith("arn:"):
            return
        # ARN format: arn:partition:service:region:account:resource
        parts = ci_id.split(":")
        if len(parts) >= 4 and parts[3]:
            # Only override if region is still the default
            if self._config.get("region") == self.DEFAULT_REGION:
                self._config["region"] = parts[3]

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value by key."""
        return self._config.get(key, default)

    def save(self) -> None:
        """Save current configuration to the config file."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w") as f:
            json.dump(self._config, f, indent=2)

    @property
    def ci_id(self) -> Optional[str]:
        """Get the Code Interpreter ID."""
        return self._config.get("ci_id")

    @property
    def region(self) -> str:
        """Get the AWS region."""
        return self._config.get("region", self.DEFAULT_REGION)

    @property
    def profile(self) -> str:
        """Get the AWS profile name."""
        return self._config.get("profile", self.DEFAULT_PROFILE)

    @property
    def endpoint_url(self) -> Optional[str]:
        """Get custom endpoint URL (for beta/gamma stages)."""
        return self._config.get("endpoint_url")
