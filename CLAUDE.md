# CLAUDE.md

If you are Claude Code (or another AI coding agent) and someone has asked you to
set up this project for them, follow **AGENTS.md** in this same directory. It is
the full step-by-step setup runbook, including the Google access steps only a
human can do and the safety rules around secrets and sending email.

Quick orientation:
- This is `seo-digest`: it writes a weekly SEO + traffic digest from Google
  Search Console and GA4 for one website. Read-only.
- Entry point: `python -m seo_digest` (see `python -m seo_digest --help`).
- Pure, testable logic lives in `seo_digest/digest.py`; tests in `tests/`.
- Never commit `config.yaml`, the service-account `.json` key, or any password.
  They are gitignored and read from environment variables.

Claude Code users can also run the `/setup-seo-digest` command in
`.claude/commands/` to start the guided setup.
