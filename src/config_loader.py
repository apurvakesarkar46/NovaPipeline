"""Configuration loader for NovaMart ETL Pipeline.

Member 1: Apurva (Work Order H - Make the Pipeline Configurable)
Loads JSON settings and resolves environment-variable placeholders such as
${MYSQL_PASSWORD} so no real credentials are ever hard-coded in git.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

ENV_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _resolve_placeholders(value: Any) -> Any:
    """Recursively substitute ${ENV_VAR} strings with environment values."""
    if isinstance(value, dict):
        return {k: _resolve_placeholders(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_placeholders(item) for item in value]
    if isinstance(value, str):
        def replacer(match: re.Match[str]) -> str:
            var_name = match.group(1)
            return os.getenv(var_name, match.group(0))
        return ENV_PATTERN.sub(replacer, value)
    return value


def get_project_root() -> Path:
    """Return repository root directory (parent of src/)."""
    return Path(__file__).resolve().parent.parent


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load pipeline JSON config and resolve paths relative to project root."""
    root = get_project_root()
    if config_path is None:
        cfg_file = root / "config" / "pipeline_config.json"
    else:
        cfg_file = Path(config_path)
        if not cfg_file.is_absolute():
            cfg_file = root / cfg_file

    if not cfg_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {cfg_file}")

    with open(cfg_file, "r", encoding="utf-8") as fh:
        raw_config = json.load(fh)

    cfg = _resolve_placeholders(raw_config)

    # Apply direct env overrides if set
    if os.getenv("MYSQL_HOST"):
        cfg["database"]["host"] = os.getenv("MYSQL_HOST")
    if os.getenv("MYSQL_PORT"):
        cfg["database"]["port"] = int(os.getenv("MYSQL_PORT", "3306"))
    if os.getenv("MYSQL_USER"):
        cfg["database"]["user"] = os.getenv("MYSQL_USER")
    if os.getenv("MYSQL_PASSWORD"):
        cfg["database"]["password"] = os.getenv("MYSQL_PASSWORD")
    if os.getenv("MYSQL_DATABASE"):
        cfg["database"]["database"] = os.getenv("MYSQL_DATABASE")

    cfg["_project_root"] = str(root)
    return cfg


def resolve_path(cfg: dict[str, Any], path_str: str) -> Path:
    """Resolve a path relative to project root."""
    p = Path(path_str)
    if p.is_absolute():
        return p
    return Path(cfg["_project_root"]) / p


def ensure_runtime_dirs(cfg: dict[str, Any]) -> None:
    """Ensure output directories exist before running the pipeline."""
    for key in ("processed_dir", "rejected_dir", "reports_dir", "screenshots_dir", "diagrams_dir"):
        if key in cfg.get("paths", {}):
            resolve_path(cfg, cfg["paths"][key]).mkdir(parents=True, exist_ok=True)
