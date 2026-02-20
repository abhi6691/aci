"""Tests for ConfigManager with 3-layer precedence: config file < env vars < CLI flags."""

import json

import pytest
from pathlib import Path

from ci_shell.config import ConfigManager, get_config_dir


class TestConfigDefaults:
    """Test default configuration when no config file exists."""

    def test_defaults_when_no_config_file(self, tmp_path):
        """ConfigManager with nonexistent path returns sensible defaults."""
        config_file = tmp_path / "nonexistent" / "config.json"

        cfg = ConfigManager(config_path=config_file)

        assert cfg.ci_id is None
        assert cfg.region == "us-west-2"
        assert cfg.profile == "default"


class TestConfigFileLoading:
    """Test loading configuration from JSON files."""

    def test_config_file_loading(self, tmp_path):
        """Config file values are loaded correctly, with defaults for missing keys."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({
            "ci_id": "ci-from-file",
            "region": "eu-west-1",
        }))

        cfg = ConfigManager(config_path=config_file)

        assert cfg.ci_id == "ci-from-file"
        assert cfg.region == "eu-west-1"
        assert cfg.profile == "default"  # Not in file, uses default

    def test_config_file_with_all_keys(self, tmp_path):
        """Config file with all keys loads all values."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({
            "ci_id": "ci-full",
            "region": "ap-northeast-1",
            "profile": "staging",
        }))

        cfg = ConfigManager(config_path=config_file)

        assert cfg.ci_id == "ci-full"
        assert cfg.region == "ap-northeast-1"
        assert cfg.profile == "staging"

    def test_invalid_json_raises_error(self, tmp_path):
        """Invalid JSON in config file raises RuntimeError."""
        config_file = tmp_path / "config.json"
        config_file.write_text("not json")

        with pytest.raises(RuntimeError, match="Failed to load config"):
            ConfigManager(config_path=config_file)


class TestEnvVarOverrides:
    """Test environment variable overrides over config file values."""

    def test_env_var_overrides_config_file(self, tmp_path, monkeypatch):
        """Environment variables override values from config file."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({
            "ci_id": "ci-from-file",
            "region": "eu-west-1",
        }))

        monkeypatch.setenv("CI_SHELL_CI_ID", "ci-from-env")

        cfg = ConfigManager(config_path=config_file)

        assert cfg.ci_id == "ci-from-env"  # Env wins over file
        assert cfg.region == "eu-west-1"   # No env override, file value kept

    def test_env_var_overrides_default(self, monkeypatch, tmp_path):
        """Environment variables override default values when no config file exists."""
        config_file = tmp_path / "nonexistent" / "config.json"

        monkeypatch.setenv("AWS_REGION", "ap-southeast-1")

        cfg = ConfigManager(config_path=config_file)

        assert cfg.region == "ap-southeast-1"  # Env wins over default


class TestCLIArgOverrides:
    """Test CLI argument overrides over environment variables and config file."""

    def test_cli_arg_overrides_env_var(self, tmp_path, monkeypatch):
        """CLI arguments override environment variables."""
        config_file = tmp_path / "nonexistent" / "config.json"

        monkeypatch.setenv("CI_SHELL_CI_ID", "env-val")

        cfg = ConfigManager(config_path=config_file, ci_id="cli-val")

        assert cfg.ci_id == "cli-val"  # CLI wins over env

    def test_cli_arg_overrides_all_sources(self, tmp_path, monkeypatch):
        """CLI arguments override both config file and environment variables for all keys."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({
            "ci_id": "ci-from-file",
            "region": "eu-west-1",
            "profile": "file-profile",
        }))

        monkeypatch.setenv("CI_SHELL_CI_ID", "ci-from-env")
        monkeypatch.setenv("AWS_REGION", "us-east-1")
        monkeypatch.setenv("AWS_PROFILE", "env-profile")

        cfg = ConfigManager(
            config_path=config_file,
            ci_id="ci-from-cli",
            region="ap-south-1",
            profile="cli-profile",
        )

        assert cfg.ci_id == "ci-from-cli"      # CLI wins
        assert cfg.region == "ap-south-1"       # CLI wins
        assert cfg.profile == "cli-profile"     # CLI wins

    def test_none_cli_arg_preserves_lower_precedence(self, tmp_path, monkeypatch):
        """Passing None as CLI arg preserves the env var / file value (regression test)."""
        config_file = tmp_path / "nonexistent" / "config.json"

        monkeypatch.setenv("CI_SHELL_CI_ID", "env-val")

        cfg = ConfigManager(config_path=config_file, ci_id=None)

        assert cfg.ci_id == "env-val"  # None does NOT override env


class TestXDGCompliance:
    """Test XDG Base Directory Specification compliance."""

    def test_xdg_config_home_respected(self, tmp_path, monkeypatch):
        """get_config_dir() respects XDG_CONFIG_HOME environment variable."""
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

        config_dir = get_config_dir()

        assert config_dir == tmp_path / "ci-shell"
        assert config_dir.exists()
