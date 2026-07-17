"""Optional email delivery for the digest.

Sends the markdown digest as a simple HTML email over SMTP. The password is
read from the SEO_DIGEST_SMTP_PASSWORD environment variable, never the config
file. Sending is off by default and only happens when you ask for it.
"""

from __future__ import annotations

import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

from .config import EmailConfig


class EmailError(Exception):
    """Raised when the digest email cannot be sent."""


def _markdown_to_basic_html(markdown_text: str) -> str:
    """A minimal, dependency-free markdown-to-HTML pass for the email body.

    This is intentionally simple: it preserves the digest's readability in an
    email client without pulling in a markdown library. The markdown file
    remains the canonical output.
    """
    lines = markdown_text.splitlines()
    html: list[str] = []
    in_table = False
    seen_separator = False

    def close_table():
        nonlocal in_table, seen_separator
        if in_table:
            html.append("</table>")
            in_table = False
        seen_separator = False

    def _is_separator(text: str) -> bool:
        inner = text.replace("|", "").strip()
        return bool(inner) and set(inner) <= {"-", ":", " "}

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if not in_table:
                # First pipe-line opens the table as its header row.
                html.append('<table cellpadding="6" style="border-collapse:collapse;font-size:13px;">')
                in_table = True
                seen_separator = False
                html.append("<tr>" + "".join(
                    f'<th style="border-bottom:2px solid #ddd;text-align:left;">{escape(c)}</th>'
                    for c in cells
                ) + "</tr>")
                continue
            if not seen_separator and _is_separator(stripped):
                # Only the one header/body separator row is dropped; a later data
                # row that happens to be all dashes is kept.
                seen_separator = True
                continue
            html.append("<tr>" + "".join(
                f'<td style="border-bottom:1px solid #eee;">{escape(c)}</td>' for c in cells
            ) + "</tr>")
            continue

        close_table()

        if stripped.startswith("# "):
            html.append(f"<h1 style='font-size:22px;'>{escape(stripped[2:])}</h1>")
        elif stripped.startswith("## "):
            html.append(f"<h2 style='font-size:17px;margin-top:24px;'>{escape(stripped[3:])}</h2>")
        elif stripped.startswith("### "):
            html.append(f"<h3 style='font-size:14px;color:#555;'>{escape(stripped[4:])}</h3>")
        elif stripped.startswith("- "):
            html.append(f"<div>&bull; {escape(stripped[2:])}</div>")
        elif stripped == "---":
            html.append("<hr style='border:none;border-top:1px solid #eee;margin:20px 0;'>")
        elif stripped:
            html.append(f"<p style='margin:6px 0;'>{escape(stripped)}</p>")

    close_table()
    body = "\n".join(html)
    return (
        "<div style=\"font-family:-apple-system,Segoe UI,Arial,sans-serif;"
        "max-width:760px;margin:0 auto;color:#222;\">" + body + "</div>"
    )


def send_digest(cfg: EmailConfig, subject: str, markdown_text: str) -> None:
    """Send the digest via SMTP. Raises EmailError on failure."""
    if not cfg.password:
        raise EmailError(
            "email is enabled but SEO_DIGEST_SMTP_PASSWORD is not set. "
            "Export it before running, or set email.enabled: false."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = cfg.from_address
    msg["To"] = ", ".join(cfg.to_addresses)
    msg.attach(MIMEText(markdown_text, "plain", "utf-8"))
    msg.attach(MIMEText(_markdown_to_basic_html(markdown_text), "html", "utf-8"))

    # Verify the server's TLS certificate on both paths. smtplib does NOT do this
    # by default (its fallback context is unverified), which would let an on-path
    # attacker capture the SMTP password. create_default_context() verifies the
    # certificate chain and hostname.
    context = ssl.create_default_context()
    try:
        if cfg.smtp_port == 465:
            with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=context) as server:
                server.login(cfg.username, cfg.password)
                server.sendmail(cfg.from_address, cfg.to_addresses, msg.as_string())
        else:
            with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port) as server:
                server.starttls(context=context)
                server.login(cfg.username, cfg.password)
                server.sendmail(cfg.from_address, cfg.to_addresses, msg.as_string())
    except (smtplib.SMTPException, ssl.SSLError, OSError) as exc:
        raise EmailError(f"Failed to send digest email: {exc}") from exc
