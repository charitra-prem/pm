"""Prem App Dashboard - Configuration module."""

from pathlib import Path
import os
import yaml
from typing import Any
from dotenv import load_dotenv

CONFIG_PATH = Path(__file__).parent / "widgets.yaml"
# Load .env from dashboard root (dashboard/.env)
_ENV_PATH = Path(__file__).parent.parent.parent / ".env"


def load_config() -> dict[str, Any]:
    """Load dashboard configuration from YAML file and environment variables."""
    load_dotenv(_ENV_PATH)

    if not CONFIG_PATH.exists():
        config = get_default_config()
    else:
        with open(CONFIG_PATH) as f:
            config = yaml.safe_load(f)

    # Override with environment variables
    config = _apply_env_overrides(config)
    return config


def _apply_env_overrides(config: dict[str, Any]) -> dict[str, Any]:
    """Apply environment variable overrides to config."""
    api = config.setdefault("api", {})

    # LLM config
    llm = api.setdefault("llm", {})
    if os.environ.get("DASHBOARD_LLM_ENDPOINT"):
        llm["endpoint"] = os.environ["DASHBOARD_LLM_ENDPOINT"]
    if os.environ.get("DASHBOARD_LLM_MODEL"):
        llm["model"] = os.environ["DASHBOARD_LLM_MODEL"]
    if os.environ.get("DASHBOARD_LLM_MAX_TOKENS"):
        llm["max_tokens"] = int(os.environ["DASHBOARD_LLM_MAX_TOKENS"])

    # Linear config
    linear = api.setdefault("linear", {})
    if os.environ.get("LINEAR_API_KEY"):
        linear["api_key"] = os.environ["LINEAR_API_KEY"]
    if os.environ.get("LINEAR_TEAM_ID"):
        linear["team_id"] = os.environ["LINEAR_TEAM_ID"]

    # GitHub config
    github = api.setdefault("github", {})
    if os.environ.get("GITHUB_TOKEN"):
        github["token"] = os.environ["GITHUB_TOKEN"]
    if os.environ.get("GITHUB_REPO"):
        # Single repo from env
        github["repo"] = os.environ["GITHUB_REPO"]
    if os.environ.get("GITHUB_REPOS"):
        # Multiple repos from env (comma-separated)
        github["repos"] = [r.strip() for r in os.environ["GITHUB_REPOS"].split(",")]

    # Sprint config
    sprint = config.setdefault("sprint", {})
    if os.environ.get("SPRINT_NAME"):
        sprint["name"] = os.environ["SPRINT_NAME"]
    if os.environ.get("SPRINT_START_DATE"):
        sprint["start_date"] = os.environ["SPRINT_START_DATE"]
    if os.environ.get("SPRINT_END_DATE"):
        sprint["end_date"] = os.environ["SPRINT_END_DATE"]

    return config


def save_config(config: dict[str, Any]) -> None:
    """Save dashboard configuration to YAML file."""
    with open(CONFIG_PATH, "w") as f:
        yaml.dump(config, f, default_flow_style=False)


def get_default_config() -> dict[str, Any]:
    """Return default configuration."""
    return {
        "api": {
            "llm": {
                "endpoint": "https://sgl-b24c14f6a157.prem.io/v1/chat/completions",
                "model": "zai-org/GLM-4.7",
                "max_tokens": 1500,
            },
            "linear": {"api_key": "", "team_id": ""},
            "github": {"token": "", "repo": ""},
        },
        "dashboard": {
            "title": "Prem App Dashboard",
            "refresh_interval": 300,
            "auto_refresh": True,
        },
        "widgets": [],
    }


def get_enabled_widgets(config: dict[str, Any]) -> list[dict[str, Any]]:
    """Return list of enabled widgets."""
    return [w for w in config.get("widgets", []) if w.get("enabled", True)]


def toggle_widget(config: dict[str, Any], widget_id: str) -> dict[str, Any]:
    """Toggle a widget's enabled state."""
    for widget in config.get("widgets", []):
        if widget.get("id") == widget_id:
            widget["enabled"] = not widget.get("enabled", True)
            break
    return config


def check_api_config(config: dict[str, Any]) -> dict[str, bool]:
    """Check which APIs are configured."""
    api = config.get("api", {})
    github = api.get("github", {})
    has_github = bool(
        github.get("token") and (github.get("repo") or github.get("repos"))
    )
    return {
        "llm": bool(api.get("llm", {}).get("endpoint")),
        "linear": bool(api.get("linear", {}).get("api_key")),
        "github": has_github,
    }
