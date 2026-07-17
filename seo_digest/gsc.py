"""Google Search Console data collection for one site over a date window.

Returns plain dicts (no Google objects), so the digest builder and the tests
can work without any network access.
"""

from __future__ import annotations

import time

# Be polite to the API between calls.
_API_SLEEP = 0.2


def _round_metrics(row: dict) -> dict:
    """Map one GSC API row to a clean metric block.

    clicks/impressions are counts. ctr is stored as a percentage (0-100).
    position is the average result position (lower is better).
    """
    return {
        "clicks": int(row.get("clicks", 0) or 0),
        "impressions": int(row.get("impressions", 0) or 0),
        "ctr": round(float(row.get("ctr", 0.0) or 0.0) * 100, 2),
        "position": round(float(row.get("position", 0.0) or 0.0), 2),
    }


def build_service(credentials):
    """Build an authenticated Search Console API client."""
    from googleapiclient.discovery import build

    return build("searchconsole", "v1", credentials=credentials, cache_discovery=False)


def fetch_window(service, site_url: str, start_date: str, end_date: str,
                 query_limit: int = 100, page_limit: int = 25) -> dict:
    """Fetch Search Console metrics for site_url between start_date and end_date.

    Both dates are inclusive, formatted YYYY-MM-DD. Returns:
        {
          "totals": {clicks, impressions, ctr, position},
          "top_queries": [{query, clicks, impressions, ctr, position}, ...],
          "top_pages":   [{page,  clicks, impressions, ctr, position}, ...],
        }
    """
    def _query(body: dict) -> dict:
        return service.searchanalytics().query(siteUrl=site_url, body=body).execute()

    result: dict = {"totals": {}, "top_queries": [], "top_pages": []}

    # Overall totals (no dimensions).
    resp = _query({"startDate": start_date, "endDate": end_date, "rowLimit": 1})
    rows = resp.get("rows", [])
    result["totals"] = _round_metrics(rows[0]) if rows else _round_metrics({})
    time.sleep(_API_SLEEP)

    # Top queries by impressions.
    resp = _query({
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": ["query"],
        "rowLimit": query_limit,
    })
    result["top_queries"] = [
        {"query": r["keys"][0], **_round_metrics(r)} for r in resp.get("rows", [])
    ]
    time.sleep(_API_SLEEP)

    # Top pages by impressions.
    resp = _query({
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": ["page"],
        "rowLimit": page_limit,
    })
    result["top_pages"] = [
        {"page": r["keys"][0], **_round_metrics(r)} for r in resp.get("rows", [])
    ]

    return result


def fetch_current_and_prior(service, site_url: str, windows: dict) -> dict:
    """Fetch the current and prior windows. `windows` comes from digest.date_windows()."""
    current = fetch_window(
        service, site_url, windows["gsc_current_start"], windows["gsc_current_end"]
    )
    time.sleep(_API_SLEEP)
    prior = fetch_window(
        service, site_url, windows["gsc_prior_start"], windows["gsc_prior_end"]
    )
    return {"current": current, "prior": prior}
