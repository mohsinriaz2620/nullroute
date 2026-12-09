"""YAML configuration loader with environment variable overrides."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from nullroute.config.models import NullRouteConfig


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """Apply NULLROUTE_<SECTION>__<KEY> environment variable overrides."""
    prefix = "NULLROUTE_"
    for key, val in os.environ.items():
        if not key.startswith(prefix):
            continue
        parts = key[len(prefix) :].lower().split("__")
        if len(parts) != 2:
            continue
        section, field = parts
        sec_dict = data.setdefault(section, {})
        if isinstance(sec_dict, dict):
            sec_dict[field] = yaml.safe_load(val)
    return data


def load_config(path: Path | str | None = None) -> NullRouteConfig:
    """Load and validate NullRouteConfig from a YAML file (or defaults if omitted)."""
    raw: dict[str, Any] = {}
    if path is not None:
        cfg_path = Path(path)
        if cfg_path.exists():
            loaded = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                raw = loaded
    _apply_env_overrides(raw)
    return NullRouteConfig.model_validate(raw)


def load_blocklist_defaults(path: Path | str) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    loaded = yaml.safe_load(p.read_text(encoding="utf-8"))
    if isinstance(loaded, dict) and isinstance(loaded.get("lists"), list):
        return [item for item in loaded["lists"] if isinstance(item, dict)]
    return []
