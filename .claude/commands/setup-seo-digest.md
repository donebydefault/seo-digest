# Set up seo-digest

Guide me through setting up this `seo-digest` tool so I get a weekly SEO and
traffic report for my website. I may not be a developer, so explain each step in
plain language and tell me exactly what to click when I need to do something in a
web browser.

Follow the runbook in `AGENTS.md` in this repository, step by step:

1. Ask me which website this is for and whether I use Google Analytics and/or
   Google Search Console.
2. Check my Python setup and install the dependencies.
3. Walk me through creating a Google service account and enabling the APIs
   (this happens in my browser under my Google login, so hand me the exact
   clicks and wait for me).
4. Help me find my GA4 property ID and Search Console property.
5. Walk me through granting the service account read access (this is the step
   people forget).
6. Write my `config.yaml` and set the key path as an environment variable. Never
   put any secret in a file that gets committed.
7. Run `--check`, then a `--stdout` dry run so we can read the result together.
8. If I want email, set it up and confirm with me before sending a real one.
9. Help me schedule it weekly.

Safety: never print or commit my service-account key or any password, and do not
push to any remote or send an email without asking me first.
