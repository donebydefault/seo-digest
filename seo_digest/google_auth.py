"""Google service-account authentication for seo-digest.

The service-account key is a secret. It is read from the environment, never
from the config file or the repo:

  SEO_DIGEST_SERVICE_ACCOUNT       path to the downloaded service-account .json
  SEO_DIGEST_SERVICE_ACCOUNT_JSON  the .json contents inline (used in CI, e.g.
                                   a GitHub Actions secret)
  GOOGLE_APPLICATION_CREDENTIALS   standard Google fallback path

Read-only scopes only: this tool never writes to your Google account.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Read-only. seo-digest only ever reads your analytics and search data.
SCOPES = [
    "https://www.googleapis.com/auth/analytics.readonly",
    "https://www.googleapis.com/auth/webmasters.readonly",
]


class AuthError(Exception):
    """Raised when service-account credentials cannot be loaded."""


def load_credentials():
    """Return google.oauth2 service-account credentials, or raise AuthError."""
    try:
        from google.oauth2 import service_account
    except ImportError as exc:
        raise AuthError(
            "Google auth libraries are not installed. "
            "Run: pip install -r requirements.txt"
        ) from exc

    raw_json = os.environ.get("SEO_DIGEST_SERVICE_ACCOUNT_JSON")
    if raw_json:
        try:
            info = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise AuthError(
                "SEO_DIGEST_SERVICE_ACCOUNT_JSON is set but is not valid JSON."
            ) from exc
        try:
            return service_account.Credentials.from_service_account_info(
                info, scopes=SCOPES
            )
        except ValueError as exc:
            # Do not include the parsed key material in the message.
            raise AuthError(
                "SEO_DIGEST_SERVICE_ACCOUNT_JSON is not a valid service-account key "
                f"(missing required fields): {exc}"
            ) from exc

    path = (
        os.environ.get("SEO_DIGEST_SERVICE_ACCOUNT")
        or os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    )
    if not path:
        raise AuthError(
            "No service account configured. Set SEO_DIGEST_SERVICE_ACCOUNT to the "
            "path of your service-account JSON key (or SEO_DIGEST_SERVICE_ACCOUNT_JSON "
            "to its contents). AGENTS.md walks through creating one."
        )

    p = Path(path).expanduser()
    if not p.exists():
        raise AuthError(f"Service-account key file not found: {p}")

    _warn_if_inside_repo(p)

    try:
        return service_account.Credentials.from_service_account_file(
            str(p), scopes=SCOPES
        )
    except (ValueError, json.JSONDecodeError) as exc:
        raise AuthError(
            f"The file at {p} is not a valid service-account JSON key: {exc}"
        ) from exc


def _warn_if_inside_repo(key_path: Path) -> None:
    """Warn loudly if the key sits inside this working tree, where a stray
    `git add .` could commit it. .gitignore covers the common names, but a key
    is a secret and should live outside the repo entirely.
    """
    try:
        resolved = key_path.resolve()
        cwd = Path.cwd().resolve()
    except OSError:
        return
    if resolved == cwd or cwd in resolved.parents:
        print(
            f"[seo-digest] WARNING: your service-account key ({resolved.name}) is "
            "inside the project folder. Move it outside the repo so it can never be "
            "committed. Keys are secrets.",
            file=sys.stderr,
        )
