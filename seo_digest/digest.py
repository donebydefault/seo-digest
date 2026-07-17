"""Digest assembly: date windows, week-over-week deltas, and markdown rendering.

Every function here is pure (plain dicts in, string/dict out) so the whole
report can be tested with fixtures and no network access.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# Date windows
# ---------------------------------------------------------------------------

def date_windows(anchor: date | None = None, window_days: int = 7,
                 gsc_lag_days: int = 3) -> dict:
    """Compute the current and prior comparison windows.

    GA4 data is near-real-time, so its current window ends yesterday. Search
    Console finalizes ~3 days late, so its window ends `gsc_lag_days` before
    today, keeping the comparison complete-week vs complete-week. All dates are
    inclusive ISO strings (YYYY-MM-DD).
    """
    if anchor is None:
        anchor = date.today()
    span = timedelta(days=window_days - 1)

    ga4_current_end = anchor - timedelta(days=1)
    ga4_current_start = ga4_current_end - span
    ga4_prior_end = ga4_current_start - timedelta(days=1)
    ga4_prior_start = ga4_prior_end - span

    gsc_current_end = anchor - timedelta(days=gsc_lag_days)
    gsc_current_start = gsc_current_end - span
    gsc_prior_end = gsc_current_start - timedelta(days=1)
    gsc_prior_start = gsc_prior_end - span

    return {
        "window_days": window_days,
        "ga4_current_start": ga4_current_start.isoformat(),
        "ga4_current_end": ga4_current_end.isoformat(),
        "ga4_prior_start": ga4_prior_start.isoformat(),
        "ga4_prior_end": ga4_prior_end.isoformat(),
        "gsc_current_start": gsc_current_start.isoformat(),
        "gsc_current_end": gsc_current_end.isoformat(),
        "gsc_prior_start": gsc_prior_start.isoformat(),
        "gsc_prior_end": gsc_prior_end.isoformat(),
    }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_int(n) -> str:
    try:
        return f"{int(round(float(n))):,}"
    except (TypeError, ValueError):
        return str(n)


def _fmt_float(n, places: int = 1) -> str:
    try:
        return f"{float(n):.{places}f}"
    except (TypeError, ValueError):
        return str(n)


def _fmt_duration(seconds) -> str:
    try:
        s = int(round(float(seconds)))
    except (TypeError, ValueError):
        return str(seconds)
    m, s = divmod(s, 60)
    return f"{m}m {s:02d}s"


def _fmt_position(p) -> str:
    """Average position, or 'n/a' when 0 (Search Console's empty-week sentinel)."""
    try:
        val = float(p)
    except (TypeError, ValueError):
        return str(p)
    return "n/a" if val == 0 else f"{val:.1f}"


def _cell(value) -> str:
    """Sanitize a free-text value (a search query, page path, or channel name)
    before it enters a markdown table.

    Search Console reports whatever queries a site accrues impressions for, and a
    third party can influence those strings, so treat them as untrusted. We
    neutralize raw HTML (so a markdown renderer that passes HTML through cannot
    execute an injected `<img onerror=...>`), defang markdown link/image/code
    syntax, flatten newlines and control characters, and remove the table
    delimiter so a stray pipe cannot add or shift columns.
    """
    s = "".join(ch if ch >= " " else " " for ch in str(value))
    s = re.sub(r"\s+", " ", s).strip()
    s = (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace("[", "&#91;").replace("]", "&#93;").replace("`", "&#96;")
    )
    s = s.replace("|", "/")
    return s or "-"


def pct_change(current, prior):
    """Percent change from prior to current. None if it cannot be computed."""
    try:
        current = float(current)
        prior = float(prior)
    except (TypeError, ValueError):
        return None
    if prior == 0:
        return None
    return (current - prior) / prior * 100.0


def change_label(current, prior, lower_is_better: bool = False,
                 point_delta: bool = False, zero_is_missing: bool = False) -> str:
    """Human phrase for a week-over-week change.

    point_delta=True shows an absolute delta (for rates/positions) instead of a
    percentage. lower_is_better flips the wording for metrics like average
    position, where a decrease is an improvement. zero_is_missing=True treats a 0
    on either side as "no data" rather than a real measurement: Search Console
    returns position/CTR of 0 for an empty week, and computing a direction across
    that boundary would report the opposite of the truth (a brand-new site that
    started ranking would read as "declined").
    """
    try:
        cur = float(current)
        pri = float(prior)
    except (TypeError, ValueError):
        return "n/a"

    if zero_is_missing and (cur == 0 or pri == 0):
        return "no data yet"

    if point_delta:
        delta = cur - pri
        if abs(delta) < 0.05:
            return "no change"
        improved = (delta < 0) if lower_is_better else (delta > 0)
        arrow = "improved" if improved else "declined"
        return f"{arrow} {abs(delta):.1f}"

    if pri == 0:
        if cur == 0:
            return "no change"
        return "new this week"
    pct = pct_change(cur, pri)
    if abs(round(pct, 1)) < 0.05:
        # Guard against a "-0.0%" artifact from a tiny negative change.
        return "no change"
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.1f}%"


# ---------------------------------------------------------------------------
# Rising queries
# ---------------------------------------------------------------------------

def rising_queries(current_queries: list[dict], prior_queries: list[dict],
                   limit: int = 10) -> list[dict]:
    """Queries with the biggest impression gain week over week.

    Returns rows of {query, impressions, prior_impressions, clicks, delta}.
    Newly-appearing queries count their full impressions as the gain.
    """
    prior_by_q = {q["query"]: q for q in prior_queries}
    rows = []
    for q in current_queries:
        prior = prior_by_q.get(q["query"])
        prior_impr = prior["impressions"] if prior else 0
        delta = q["impressions"] - prior_impr
        if delta <= 0:
            continue
        rows.append({
            "query": q["query"],
            "impressions": q["impressions"],
            "prior_impressions": prior_impr,
            "clicks": q["clicks"],
            "delta": delta,
        })
    rows.sort(key=lambda r: r["delta"], reverse=True)
    return rows[:limit]


# ---------------------------------------------------------------------------
# Markdown sections
# ---------------------------------------------------------------------------

def _md_table(headers: list[str], aligns: list[str], rows: list[list[str]]) -> str:
    """Render a GitHub-flavored markdown table. aligns entries: 'l' or 'r'."""
    sep = {"l": "---", "r": "--:"}
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join(sep[a] for a in aligns) + " |"
    body = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    return "\n".join([head, rule, body]) if rows else ""


def _summary_bullets(gsc: dict | None, ga4: dict | None) -> list[str]:
    bullets: list[str] = []
    if gsc:
        c, p = gsc["current"]["totals"], gsc["prior"]["totals"]
        bullets.append(
            f"- **Search clicks:** {_fmt_int(c['clicks'])} "
            f"({change_label(c['clicks'], p['clicks'])} vs last week)"
        )
        bullets.append(
            f"- **Impressions:** {_fmt_int(c['impressions'])} "
            f"({change_label(c['impressions'], p['impressions'])})"
        )
        bullets.append(
            f"- **Average position:** {_fmt_position(c['position'])} "
            f"({change_label(c['position'], p['position'], lower_is_better=True, point_delta=True, zero_is_missing=True)})"
        )
    if ga4:
        c, p = ga4["current"]["summary"], ga4["prior"]["summary"]
        bullets.append(
            f"- **Website users:** {_fmt_int(c['activeUsers'])} "
            f"({change_label(c['activeUsers'], p['activeUsers'])})"
        )
        bullets.append(
            f"- **Sessions:** {_fmt_int(c['sessions'])} "
            f"({change_label(c['sessions'], p['sessions'])})"
        )
    return bullets


def _gsc_section(gsc: dict, windows: dict) -> str:
    c, p = gsc["current"], gsc["prior"]
    ct, pt = c["totals"], p["totals"]

    metrics_table = _md_table(
        ["Metric", "This week", "Last week", "Change"],
        ["l", "r", "r", "r"],
        [
            ["Clicks", _fmt_int(ct["clicks"]), _fmt_int(pt["clicks"]), change_label(ct["clicks"], pt["clicks"])],
            ["Impressions", _fmt_int(ct["impressions"]), _fmt_int(pt["impressions"]), change_label(ct["impressions"], pt["impressions"])],
            ["Avg CTR", f"{_fmt_float(ct['ctr'], 2)}%", f"{_fmt_float(pt['ctr'], 2)}%", change_label(ct["ctr"], pt["ctr"], point_delta=True, zero_is_missing=True)],
            ["Avg position", _fmt_position(ct["position"]), _fmt_position(pt["position"]), change_label(ct["position"], pt["position"], lower_is_better=True, point_delta=True, zero_is_missing=True)],
        ],
    )

    top_q = _md_table(
        ["Query", "Clicks", "Impressions", "Avg position"],
        ["l", "r", "r", "r"],
        [
            [_cell(q["query"]), _fmt_int(q["clicks"]), _fmt_int(q["impressions"]), _fmt_position(q["position"])]
            for q in c["top_queries"][:10]
        ],
    ) or "_No query data yet._"

    risers = rising_queries(c["top_queries"], p["top_queries"])
    rising_tbl = _md_table(
        ["Query", "Impressions", "Gain vs last week"],
        ["l", "r", "r"],
        [[_cell(r["query"]), _fmt_int(r["impressions"]), f"+{_fmt_int(r['delta'])}"] for r in risers],
    ) or "_No rising queries this week._"

    top_p = _md_table(
        ["Page", "Clicks", "Impressions"],
        ["l", "r", "r"],
        [[_cell(q["page"]), _fmt_int(q["clicks"]), _fmt_int(q["impressions"])] for q in c["top_pages"][:10]],
    ) or "_No page data yet._"

    return "\n\n".join([
        "## Search performance (Google Search Console)",
        f"_Search Console data for {windows['gsc_current_start']} to {windows['gsc_current_end']} (it lags a few days behind Analytics)._",
        metrics_table,
        "### Top queries this week",
        top_q,
        "### Rising queries (biggest impression gain)",
        rising_tbl,
        "### Top landing pages from search",
        top_p,
    ])


def _ga4_section(ga4: dict, windows: dict) -> str:
    c, p = ga4["current"], ga4["prior"]
    cs, ps = c["summary"], p["summary"]

    metrics_table = _md_table(
        ["Metric", "This week", "Last week", "Change"],
        ["l", "r", "r", "r"],
        [
            ["Users", _fmt_int(cs["activeUsers"]), _fmt_int(ps["activeUsers"]), change_label(cs["activeUsers"], ps["activeUsers"])],
            ["New users", _fmt_int(cs["newUsers"]), _fmt_int(ps["newUsers"]), change_label(cs["newUsers"], ps["newUsers"])],
            ["Sessions", _fmt_int(cs["sessions"]), _fmt_int(ps["sessions"]), change_label(cs["sessions"], ps["sessions"])],
            ["Pageviews", _fmt_int(cs["screenPageViews"]), _fmt_int(ps["screenPageViews"]), change_label(cs["screenPageViews"], ps["screenPageViews"])],
            ["Avg session", _fmt_duration(cs["averageSessionDuration"]), _fmt_duration(ps["averageSessionDuration"]), change_label(cs["averageSessionDuration"], ps["averageSessionDuration"])],
            ["Engagement rate", f"{_fmt_float(cs['engagementRate'] * 100, 1)}%", f"{_fmt_float(ps['engagementRate'] * 100, 1)}%", change_label(cs["engagementRate"] * 100, ps["engagementRate"] * 100, point_delta=True, zero_is_missing=True)],
        ],
    )

    top_p = _md_table(
        ["Page", "Views"],
        ["l", "r"],
        [[_cell(pg["page"]), _fmt_int(pg["views"])] for pg in c["top_pages"][:10]],
    ) or "_No page data yet._"

    channels = _md_table(
        ["Channel", "Sessions"],
        ["l", "r"],
        [[_cell(ch["channel"]), _fmt_int(ch["sessions"])] for ch in c["channels"][:10]],
    ) or "_No channel data yet._"

    return "\n\n".join([
        "## Website traffic (Google Analytics 4)",
        f"_Analytics data for {windows['ga4_current_start']} to {windows['ga4_current_end']}._",
        metrics_table,
        "### Most-viewed pages",
        top_p,
        "### Where visitors came from",
        channels,
    ])


def build_markdown(site_name: str, windows: dict, gsc: dict | None = None,
                   ga4: dict | None = None, generated_on: str | None = None) -> str:
    """Assemble the full markdown digest. gsc/ga4 are {"current":..., "prior":...} or None."""
    parts: list[str] = [f"# {site_name} - Weekly SEO & Traffic Digest"]
    parts.append(
        f"Comparing the most recent {windows['window_days']} days with the previous "
        f"{windows['window_days']}. Each section below shows its own exact date range, "
        "because Search Console data lags a few days behind Analytics."
    )

    bullets = _summary_bullets(gsc, ga4)
    if bullets:
        parts.append("## Summary")
        parts.append("\n".join(bullets))

    if gsc:
        parts.append(_gsc_section(gsc, windows))
    if ga4:
        parts.append(_ga4_section(ga4, windows))

    footer = "---\n"
    if generated_on:
        footer += f"Generated {generated_on} by "
    else:
        footer += "Generated by "
    footer += (
        "[seo-digest](https://github.com/donebydefault/seo-digest), "
        "a free open-source tool by [Done by Default](https://donebydefault.com). "
        "Want it set up and running for you, not just the code? Point your AI agent "
        "at the repo, or visit donebydefault.com."
    )
    parts.append(footer)

    return "\n\n".join(parts) + "\n"
