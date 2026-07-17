"""Configuration loading for seo-digest.

Non-secret settings live in a YAML file (config.yaml). Secrets never do: the
service-account key and the SMTP password are read from environment variables
so they cannot be committed by accident. See AGENTS.md and the README.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(Exception):
    """Raised when the configuration is missing or invalid."""


@dataclass
class EmailConfig:
    enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 465
    username: str = ""
    from_address: str = ""
    to_addresses: list[str] = field(default_factory=list)

    @property
    def password(self) -> str:
        # The password is NEVER stored in the config file. It comes from the env.
        return os.environ.get("SEO_DIGEST_SMTP_PASSWORD", "")


@dataclass
class Config:
    site_name: str = "My Website"
    ga4_property_id: str = ""
    search_console_site: str = ""
    window_days: int = 7
    search_console_lag_days: int = 3
    output_file: str = "digest.md"
    email: EmailConfig = field(default_factory=EmailConfig)

    @property
    def ga4_enabled(self) -> bool:
        return bool(self.ga4_property_id)

    @property
    def gsc_enabled(self) -> bool:
        return bool(self.search_console_site)

    @property
    def ga4_property_path(self) -> str:
        """GA4 wants 'properties/<id>'. Accept a bare id or the full path."""
        pid = str(self.ga4_property_id).strip()
        if not pid:
            return ""
        return pid if pid.startswith("properties/") else f"properties/{pid}"


def _int_field(value, name: str, default: int) -> int:
    """Coerce a config value to int, or raise a clear ConfigError.

    A missing key (None) falls back to the default. A present-but-wrong value
    (a string typo, a null, a fractional number) fails early with a readable
    message instead of a raw TypeError/ValueError traceback later.
    """
    if value is None:
        return default
    if isinstance(value, bool):  # bool is an int subclass; reject it explicitly
        raise ConfigError(f"{name} must be a whole number, got {value!r}.")
    if isinstance(value, float) and not value.is_integer():
        raise ConfigError(f"{name} must be a whole number, got {value!r}.")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ConfigError(f"{name} must be a whole number, got {value!r}.")


def _require_yaml():
    try:
        import yaml  # noqa: F401
    except ImportError as exc:  # pragma: no cover - trivial guard
        raise ConfigError(
            "PyYAML is not installed. Run: pip install -r requirements.txt"
        ) from exc
    return yaml


def load_config(path: str | Path = "config.yaml") -> Config:
    """Load and validate config.yaml into a Config object."""
    yaml = _require_yaml()
    p = Path(path).expanduser()
    if not p.exists():
        raise ConfigError(
            f"Config file not found: {p}\n"
            "Copy config.example.yaml to config.yaml and fill it in "
            "(the README and AGENTS.md walk through every field)."
        )

    raw: dict[str, Any] = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    site = raw.get("site", {}) or {}
    window = raw.get("window", {}) or {}
    output = raw.get("output", {}) or {}
    email = raw.get("email", {}) or {}

    cfg = Config(
        site_name=str(site.get("name") or "My Website").strip(),
        ga4_property_id=str(site.get("ga4_property_id") or "").strip(),
        search_console_site=str(site.get("search_console_site") or "").strip(),
        window_days=_int_field(window.get("days"), "window.days", 7),
        search_console_lag_days=_int_field(window.get("search_console_lag_days"), "window.search_console_lag_days", 3),
        output_file=str(output.get("file") or "digest.md").strip(),
        email=EmailConfig(
            enabled=bool(email.get("enabled", False)),
            smtp_host=str(email.get("smtp_host") or "").strip(),
            smtp_port=_int_field(email.get("smtp_port"), "email.smtp_port", 465),
            username=str(email.get("username") or "").strip(),
            from_address=str(email.get("from_address") or "").strip(),
            to_addresses=[str(a).strip() for a in (email.get("to_addresses") or []) if str(a).strip()],
        ),
    )

    validate_config(cfg)
    return cfg


def validate_config(cfg: Config) -> None:
    """Fail early with a clear message rather than a cryptic API error later."""
    if not cfg.ga4_enabled and not cfg.gsc_enabled:
        raise ConfigError(
            "Nothing to report. Set at least one of site.ga4_property_id or "
            "site.search_console_site in config.yaml."
        )
    if cfg.window_days < 1:
        raise ConfigError("window.days must be at least 1.")
    if cfg.search_console_lag_days < 0:
        raise ConfigError("window.search_console_lag_days cannot be negative.")
    if cfg.email.enabled:
        missing = [
            name
            for name, val in (
                ("smtp_host", cfg.email.smtp_host),
                ("username", cfg.email.username),
                ("from_address", cfg.email.from_address),
            )
            if not val
        ]
        if not cfg.email.to_addresses:
            missing.append("to_addresses")
        if missing:
            raise ConfigError(
                "email.enabled is true but these fields are missing: "
                + ", ".join(missing)
            )
