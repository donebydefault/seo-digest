"""Command-line entry point for seo-digest.

    python -m seo_digest                 # write digest.md using config.yaml
    python -m seo_digest --stdout        # print to the terminal, write nothing
    python -m seo_digest --email         # also send it by email
    python -m seo_digest --date 2026-07-01   # anchor to a past date (for testing)

Run `python -m seo_digest --check` to validate config + credentials without
touching the Google APIs.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from . import __version__
from .config import Config, ConfigError, load_config
from .digest import build_markdown, date_windows


def _log(msg: str) -> None:
    print(f"[seo-digest] {msg}", file=sys.stderr)


def _parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="seo-digest",
        description="Write a weekly SEO + traffic digest from Search Console and GA4.",
    )
    parser.add_argument("--config", default="config.yaml", help="Path to config.yaml (default: config.yaml)")
    parser.add_argument("--out", default=None, help="Override the output markdown path")
    parser.add_argument("--stdout", action="store_true", help="Print to the terminal instead of writing a file")
    parser.add_argument("--email", action="store_true", help="Send the digest by email (requires email config)")
    parser.add_argument("--no-email", action="store_true", help="Never send email, even if config.email.enabled is true")
    parser.add_argument("--date", default=None, metavar="YYYY-MM-DD", help="Anchor date (default: today)")
    parser.add_argument("--check", action="store_true", help="Validate config + credentials, then exit (no API calls)")
    parser.add_argument("--version", action="version", version=f"seo-digest {__version__}")
    return parser.parse_args(argv)


def _resolve_anchor(arg: str | None) -> date:
    if not arg:
        return date.today()
    try:
        return datetime.strptime(arg, "%Y-%m-%d").date()
    except ValueError:
        raise ConfigError(f"Invalid --date '{arg}'. Expected YYYY-MM-DD.")


def _check(cfg: Config) -> int:
    """Validate credentials load and report what will be reported. No API calls."""
    from .google_auth import AuthError, load_credentials

    _log(f"Config OK. Site: {cfg.site_name}")
    _log(f"  Search Console: {'ON (' + cfg.search_console_site + ')' if cfg.gsc_enabled else 'off'}")
    _log(f"  GA4:            {'ON (' + cfg.ga4_property_path + ')' if cfg.ga4_enabled else 'off'}")
    _log(f"  Email:          {'ON' if cfg.email.enabled else 'off'}")
    try:
        load_credentials()
    except AuthError as exc:
        _log(f"Credentials: FAILED - {exc}")
        return 1
    _log("Credentials: loaded OK (read-only scopes).")
    _log("Check passed. Run without --check to generate the digest.")
    return 0


def run(argv=None) -> int:
    args = _parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        _log(str(exc))
        return 2

    if args.check:
        return _check(cfg)

    try:
        anchor = _resolve_anchor(args.date)
    except ConfigError as exc:
        _log(str(exc))
        return 2

    windows = date_windows(anchor, cfg.window_days, cfg.search_console_lag_days)

    # Lazy imports so --help/--check/tests do not require the Google libraries.
    from .google_auth import AuthError, load_credentials
    try:
        credentials = load_credentials()
    except AuthError as exc:
        _log(str(exc))
        return 2

    gsc_data = None
    ga4_data = None

    if cfg.gsc_enabled:
        from . import gsc
        _log(f"Fetching Search Console: {windows['gsc_current_start']} to {windows['gsc_current_end']}")
        try:
            service = gsc.build_service(credentials)
            gsc_data = gsc.fetch_current_and_prior(service, cfg.search_console_site, windows)
        except Exception as exc:  # surface a clear message, do not crash the whole run
            _log(f"Search Console fetch failed: {exc}")
            _log("Common cause: the service account is not added as a user on this "
                 "Search Console property. See AGENTS.md, step 4.")

    if cfg.ga4_enabled:
        from . import ga4
        _log(f"Fetching GA4: {windows['ga4_current_start']} to {windows['ga4_current_end']}")
        try:
            client = ga4.build_client(credentials)
            ga4_data = ga4.fetch_current_and_prior(client, cfg.ga4_property_path, windows)
        except Exception as exc:
            _log(f"GA4 fetch failed: {exc}")
            _log("Common cause: the service account is not added with Viewer access on "
                 "this GA4 property. See AGENTS.md, step 4.")

    if gsc_data is None and ga4_data is None:
        _log("No data was fetched from either source. Nothing written.")
        return 1

    generated_on = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    markdown = build_markdown(cfg.site_name, windows, gsc_data, ga4_data, generated_on)

    if args.stdout:
        print(markdown)
    else:
        out_path = Path(args.out or cfg.output_file).expanduser()
        out_path.write_text(markdown, encoding="utf-8")
        _log(f"Wrote {out_path}")

    send = cfg.email.enabled or args.email
    if args.no_email:
        send = False
    if send:
        from .email_send import EmailError, send_digest
        subject = f"{cfg.site_name} weekly digest - week of {windows.get('gsc_current_start') or windows.get('ga4_current_start')}"
        try:
            send_digest(cfg.email, subject, markdown)
            _log(f"Emailed the digest to: {', '.join(cfg.email.to_addresses)}")
        except EmailError as exc:
            _log(str(exc))
            return 1

    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
