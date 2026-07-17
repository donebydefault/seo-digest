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
        return service_account.Credentials.from_service_account_info(
            info, scopes=SCOPES
        )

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

    return service_account.Credentials.from_service_account_file(
        str(p), scopes=SCOPES
    )
