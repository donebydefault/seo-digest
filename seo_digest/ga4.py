"""Google Analytics 4 (Data API) collection for one property over a date window.

Returns plain dicts (no Google objects) so the digest builder and tests can run
without network access.
"""

from __future__ import annotations

import time

_API_SLEEP = 0.2

# Headline metrics shown in the summary + traffic table.
_SUMMARY_METRICS = [
    "activeUsers",
    "newUsers",
    "sessions",
    "screenPageViews",
    "averageSessionDuration",
    "engagementRate",
]


def build_client(credentials):
    """Build an authenticated GA4 Data API client."""
    from google.analytics.data_v1beta import BetaAnalyticsDataClient

    return BetaAnalyticsDataClient(credentials=credentials)


def _metric_value(raw: str):
    """GA4 returns every metric as a string. Cast to int or float sensibly."""
    try:
        return float(raw) if "." in raw else int(raw)
    except (TypeError, ValueError):
        return 0


def fetch_window(client, property_path: str, start_date: str, end_date: str,
                 page_limit: int = 10, channel_limit: int = 10) -> dict:
    """Fetch GA4 metrics for property_path between start_date and end_date (inclusive).

    Returns {"summary": {...}, "top_pages": [...], "channels": [...]}.
    """
    from google.analytics.data_v1beta.types import (
        DateRange,
        Dimension,
        Metric,
        OrderBy,
        RunReportRequest,
    )

    date_range = DateRange(start_date=start_date, end_date=end_date)

    # Summary totals.
    summary_req = RunReportRequest(
        property=property_path,
        date_ranges=[date_range],
        metrics=[Metric(name=m) for m in _SUMMARY_METRICS],
        limit=1,
    )
    resp = client.run_report(summary_req)
    if resp.rows:
        row = resp.rows[0]
        summary = {m: _metric_value(row.metric_values[i].value) for i, m in enumerate(_SUMMARY_METRICS)}
    else:
        summary = {m: 0 for m in _SUMMARY_METRICS}
    time.sleep(_API_SLEEP)

    # Top pages by views.
    pages_req = RunReportRequest(
        property=property_path,
        date_ranges=[date_range],
        dimensions=[Dimension(name="pagePath")],
        metrics=[Metric(name="screenPageViews")],
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="screenPageViews"), desc=True)],
        limit=page_limit,
    )
    resp = client.run_report(pages_req)
    top_pages = [
        {"page": r.dimension_values[0].value, "views": _metric_value(r.metric_values[0].value)}
        for r in resp.rows
    ]
    time.sleep(_API_SLEEP)

    # Traffic sources (default channel grouping).
    channels_req = RunReportRequest(
        property=property_path,
        date_ranges=[date_range],
        dimensions=[Dimension(name="sessionDefaultChannelGroup")],
        metrics=[Metric(name="sessions")],
        order_bys=[OrderBy(metric=OrderBy.MetricOrderBy(metric_name="sessions"), desc=True)],
        limit=channel_limit,
    )
    resp = client.run_report(channels_req)
    channels = [
        {"channel": r.dimension_values[0].value, "sessions": _metric_value(r.metric_values[0].value)}
        for r in resp.rows
    ]

    return {"summary": summary, "top_pages": top_pages, "channels": channels}


def fetch_current_and_prior(client, property_path: str, windows: dict) -> dict:
    """Fetch the current and prior windows. `windows` comes from digest.date_windows()."""
    current = fetch_window(
        client, property_path, windows["ga4_current_start"], windows["ga4_current_end"]
    )
    time.sleep(_API_SLEEP)
    prior = fetch_window(
        client, property_path, windows["ga4_prior_start"], windows["ga4_prior_end"]
    )
    return {"current": current, "prior": prior}
