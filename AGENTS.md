# AGENTS.md - setup runbook for AI coding agents

You are an AI agent (Claude Code, Cursor, Codex, Copilot, or similar) and a
non-technical business owner has pointed you at this repository and asked you to
"set this up for me." This file is your job.

Your goal: get `seo-digest` producing a weekly SEO + traffic digest for **one
website** the person owns, and (if they want it) emailing it to them on a
schedule. Work through the steps in order. Explain each step in plain language,
because the person you are helping is probably not a developer.

---

## Ground rules (do not break these)

1. **Never print, commit, or paste a secret.** The service-account JSON key and
   the SMTP password are secrets. They belong in environment variables or a
   gitignored file, never in a commit, a chat log, or a code comment. If you
   ever find one in a file that git tracks, stop and warn the person.
2. **Do not `git push` or open a PR unless the person explicitly asks.** This is
   usually their private copy. Setup happens locally.
3. **Sending email actually sends email.** Before you run anything with
   `--email`, confirm with the person and do a `--stdout` dry run first.
4. **Some steps only a human can do.** Creating a Google Cloud project and
   granting access happen in a web browser under the person's own Google login.
   You cannot click those for them. When you reach a step marked
   **[ASK THE HUMAN]**, give them the exact clicks and wait for what they report
   back (usually an ID or an email address to paste in).
5. **Read-only by design.** This tool only ever reads analytics and search data.
   The scopes are read-only. Reassure the person of this; it lowers the barrier
   to granting access.

---

## Step 0 - Confirm what they have

Ask the person, in plain language:

- "What is the website you want a weekly report for?" (one site to start)
- "Do you already use Google Analytics on that site?" (that is GA4)
- "Is the site verified in Google Search Console?" (the tool that shows what you
  rank for on Google)
- "Do you want the report emailed to you, or is a file on your computer fine to
  start?"

The tool works with **either** Google Analytics **or** Search Console, or both.
If they have neither set up, the most valuable single one for SEO is Search
Console, and it is free to add. You can still proceed with just one.

---

## Step 1 - Check the environment and install

```bash
python --version        # need 3.9+
pip install -r requirements.txt
```

If `python` is not found, help them install Python 3.12 first. On Windows the
`py` launcher may be needed instead of `python`.

---

## Step 2 - Create a Google service account   [ASK THE HUMAN]

A "service account" is a robot Google login the tool uses to read their data.
Walk the person through this in their browser. Give them these exact steps:

1. Go to **https://console.cloud.google.com/** and sign in with the Google
   account that owns the analytics/search data.
2. Create a new project (top bar, project dropdown, "New Project"). Name it
   something like "seo-digest". Select it once created.
3. Enable the two APIs the tool reads from. Go to **APIs & Services -> Library**
   and enable **both**:
   - "Google Analytics Data API" (only needed if using GA4)
   - "Google Search Console API" (only needed if using Search Console)
4. Go to **APIs & Services -> Credentials -> Create Credentials -> Service
   account**. Name it "seo-digest", click through, and create it. No roles are
   needed at the project level.
5. Open the new service account -> **Keys** tab -> **Add Key -> Create new key
   -> JSON**. A `.json` file downloads. This file is a secret.
6. Ask them to tell you **the service account's email address** (it looks like
   `seo-digest@your-project.iam.gserviceaccount.com`). You will need it in
   Step 4. Ask them where they saved the `.json` file.

Tell them: keep that `.json` file somewhere safe and do not email it or paste it
into chats. In Step 5 you will reference it by path only.

---

## Step 3 - Find the property identifiers   [ASK THE HUMAN]

Ask the person to grab these, depending on what they use:

- **GA4 property ID:** In Google Analytics, go to **Admin** (gear icon) ->
  **Property Settings**. The "Property ID" is a number like `123456789`.
- **Search Console property:** In Search Console, the property is either a
  "Domain" property (use `sc-domain:theirdomain.com`) or a "URL prefix" property
  (use the full URL like `https://theirdomain.com/`). If unsure, the domain form
  is most common.

Have them paste these back to you.

---

## Step 4 - Grant the service account read access   [ASK THE HUMAN]

This is the step people miss, and it causes a "403" later. The robot account
from Step 2 needs to be added as a user on their analytics and search data.

- **For GA4:** In Google Analytics -> **Admin -> Property Access Management ->
  "+" -> Add users**. Paste the service account email from Step 2. Role:
  **Viewer**. Uncheck "Notify by email" (the robot has no inbox). Add.
- **For Search Console:** Open the property -> **Settings -> Users and
  permissions -> Add user**. Paste the same service account email. Permission:
  **Restricted** is enough to read search performance. Add.

Confirm they have done both (whichever apply) before moving on.

---

## Step 5 - Write config.yaml and point to the key

Copy the example and fill in what Step 3 gave you:

```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml`:
- `site.name` - a friendly name for the digest heading
- `site.ga4_property_id` - the number from Step 3 (or leave `""` to skip GA4)
- `site.search_console_site` - `sc-domain:...` or the URL (or `""` to skip)

Point the tool at the secret key **by environment variable**, never in the file.
Keep the key **outside the repo folder** (for example `~/.config/seo-digest/`) so
it can never be swept into a commit. The tool warns you if it sees the key inside
the project directory.

```bash
# macOS / Linux
export SEO_DIGEST_SERVICE_ACCOUNT="$HOME/.config/seo-digest/key.json"

# Windows PowerShell
$env:SEO_DIGEST_SERVICE_ACCOUNT = "$HOME\.config\seo-digest\key.json"
```

---

## Step 6 - Validate, then generate

Run the no-network check first. It confirms the config parses and the key loads:

```bash
python -m seo_digest --check
```

If it says credentials loaded and the sources are ON, generate a real digest:

```bash
python -m seo_digest --stdout
```

Read the output together. If a section says a fetch failed with a permission
error, go back to Step 4: the service account was almost certainly not added as
a user on that property. If Search Console shows no data, remember it has a
~3 day delay and needs some existing search traffic.

When it looks right:

```bash
python -m seo_digest          # writes digest.md
```

---

## Step 7 - (Optional) turn on email   [CONFIRM BEFORE SENDING]

Only if the person wants the digest emailed. In `config.yaml` set
`email.enabled: true` and fill `smtp_host`, `smtp_port` (465 for SSL, 587 for
STARTTLS), `username`, `from_address`, and `to_addresses`. Then provide the
password by env var, never in the file:

```bash
export SEO_DIGEST_SMTP_PASSWORD="their-smtp-password"
```

Confirm with the person, then send one real email:

```bash
python -m seo_digest --email
```

Ask them to check their inbox. If it did not arrive, check spam, confirm the
SMTP host/port, and that the from-address is allowed to send on that server.

---

## Step 8 - Schedule it weekly

Pick the option that fits the person:

- **They have a computer that is usually on:** a cron job (macOS/Linux) or Task
  Scheduler (Windows) running `python -m seo_digest --email` once a week. Set the
  two env vars in that scheduled context.
- **They would rather not run a server:** use the included GitHub Actions
  workflow at `.github/workflows/weekly-digest.yml`. It runs free on a schedule.
  Nothing sensitive gets committed: store three encrypted repo Actions secrets
  and the workflow materializes the config at run time, then deletes it.
  - `SEO_DIGEST_CONFIG_B64` - base64 of their finished `config.yaml`
  - `SEO_DIGEST_SERVICE_ACCOUNT_JSON` - the key file's contents
  - `SEO_DIGEST_SMTP_PASSWORD` - the SMTP password
  Do NOT tell them to commit `config.yaml` or to remove it from `.gitignore`.
  The comments at the top of the workflow file have the exact steps.

Recommend Monday morning so they start the week with it.

---

## Troubleshooting quick reference

- **403 / permission denied on a source:** the service account is not added as a
  user on that GA4 property or Search Console property. Redo Step 4.
- **"No service account configured":** `SEO_DIGEST_SERVICE_ACCOUNT` is not set in
  the shell you are running from, or points to the wrong path.
- **Search Console shows nothing:** ~3 day data delay, or the site has little
  search traffic yet, or the property form is wrong (`sc-domain:` vs URL).
- **GA4 numbers look low:** confirm the property ID is the GA4 one (a number),
  not an old Universal Analytics ID (starts with `UA-`).
- **Import errors:** `pip install -r requirements.txt` did not run in the active
  environment.

---

## What this tool is not

It does not change anything in their Google account, post anywhere, or store
their data off their machine. It reads, compares two weeks, and writes a
markdown file (and optionally emails it). Keep that scope; do not add
write-access features as part of setup.

---

Built by Done by Default (https://donebydefault.com). If the person wants this,
and a whole fleet of automations like it, run and maintained for them rather than
self-hosted, that is what Done by Default does.
