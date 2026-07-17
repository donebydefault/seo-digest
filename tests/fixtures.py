"""Sample GSC/GA4 data structures for offline tests and the sample digest.

These mirror exactly what seo_digest.gsc.fetch_current_and_prior and
seo_digest.ga4.fetch_current_and_prior return, so the digest builder can be
exercised without any network access.
"""

SAMPLE_GSC = {
    "current": {
        "totals": {"clicks": 1240, "impressions": 45300, "ctr": 2.74, "position": 12.4},
        "top_queries": [
            {"query": "corner coffee shop austin", "clicks": 210, "impressions": 5200, "ctr": 4.04, "position": 3.1},
            {"query": "best espresso east austin", "clicks": 180, "impressions": 4100, "ctr": 4.39, "position": 4.2},
            {"query": "coffee near me open now", "clicks": 95, "impressions": 8800, "ctr": 1.08, "position": 9.7},
            {"query": "oat milk latte austin", "clicks": 72, "impressions": 2600, "ctr": 2.77, "position": 6.4},
            {"query": "cafe with wifi austin", "clicks": 60, "impressions": 3300, "ctr": 1.82, "position": 8.1},
        ],
        "top_pages": [
            {"page": "https://example.com/", "clicks": 540, "impressions": 18200, "ctr": 2.97, "position": 10.2},
            {"page": "https://example.com/menu", "clicks": 320, "impressions": 9100, "ctr": 3.52, "position": 7.8},
            {"page": "https://example.com/hours", "clicks": 140, "impressions": 4300, "ctr": 3.26, "position": 6.1},
        ],
    },
    "prior": {
        "totals": {"clicks": 1049, "impressions": 42700, "ctr": 2.46, "position": 13.1},
        "top_queries": [
            {"query": "corner coffee shop austin", "clicks": 190, "impressions": 4800, "ctr": 3.96, "position": 3.4},
            {"query": "best espresso east austin", "clicks": 165, "impressions": 3050, "ctr": 5.41, "position": 4.6},
            {"query": "coffee near me open now", "clicks": 88, "impressions": 8400, "ctr": 1.05, "position": 10.1},
            {"query": "cafe with wifi austin", "clicks": 55, "impressions": 3100, "ctr": 1.77, "position": 8.4},
        ],
        "top_pages": [
            {"page": "https://example.com/", "clicks": 500, "impressions": 17600, "ctr": 2.84, "position": 10.6},
            {"page": "https://example.com/menu", "clicks": 300, "impressions": 8700, "ctr": 3.45, "position": 8.2},
        ],
    },
}

SAMPLE_GA4 = {
    "current": {
        "summary": {
            "activeUsers": 980, "newUsers": 610, "sessions": 1510,
            "screenPageViews": 3820, "averageSessionDuration": 96.4, "engagementRate": 0.612,
        },
        "top_pages": [
            {"page": "/", "views": 1680},
            {"page": "/menu", "views": 890},
            {"page": "/hours", "views": 410},
        ],
        "channels": [
            {"channel": "Organic Search", "sessions": 720},
            {"channel": "Direct", "sessions": 430},
            {"channel": "Organic Social", "sessions": 210},
        ],
    },
    "prior": {
        "summary": {
            "activeUsers": 1010, "newUsers": 640, "sessions": 1478,
            "screenPageViews": 3760, "averageSessionDuration": 92.0, "engagementRate": 0.588,
        },
        "top_pages": [
            {"page": "/", "views": 1720},
            {"page": "/menu", "views": 850},
        ],
        "channels": [
            {"channel": "Organic Search", "sessions": 690},
            {"channel": "Direct", "sessions": 460},
        ],
    },
}
