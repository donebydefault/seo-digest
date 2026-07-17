"""Offline tests for the pure digest logic: date math, deltas, rising queries,
and markdown rendering. No network, no Google libraries required.

Run: python -m pytest    (or)    python -m unittest
"""

import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from seo_digest import digest  # noqa: E402
from tests.fixtures import SAMPLE_GA4, SAMPLE_GSC  # noqa: E402


class TestDateWindows(unittest.TestCase):
    def test_windows_are_contiguous_and_correct_length(self):
        w = digest.date_windows(anchor=date(2026, 7, 17), window_days=7, gsc_lag_days=3)
        # GA4 current ends yesterday (07-16), 7 days back to 07-10.
        self.assertEqual(w["ga4_current_end"], "2026-07-16")
        self.assertEqual(w["ga4_current_start"], "2026-07-10")
        # Prior window is the 7 days immediately before, no gap, no overlap.
        self.assertEqual(w["ga4_prior_end"], "2026-07-09")
        self.assertEqual(w["ga4_prior_start"], "2026-07-03")
        # GSC current ends 3 days before today (07-14).
        self.assertEqual(w["gsc_current_end"], "2026-07-14")
        self.assertEqual(w["gsc_current_start"], "2026-07-08")

    def test_gsc_lag_offsets_from_ga4(self):
        w = digest.date_windows(anchor=date(2026, 1, 10), window_days=7, gsc_lag_days=3)
        self.assertEqual(w["gsc_current_end"], "2026-01-07")
        self.assertEqual(w["ga4_current_end"], "2026-01-09")


class TestDeltas(unittest.TestCase):
    def test_pct_change(self):
        self.assertAlmostEqual(digest.pct_change(120, 100), 20.0)
        self.assertAlmostEqual(digest.pct_change(80, 100), -20.0)

    def test_pct_change_uncomputable(self):
        self.assertIsNone(digest.pct_change(10, 0))
        self.assertIsNone(digest.pct_change("x", 5))

    def test_change_label_percentage(self):
        self.assertEqual(digest.change_label(120, 100), "+20.0%")
        self.assertEqual(digest.change_label(90, 100), "-10.0%")

    def test_change_label_new_this_week(self):
        self.assertEqual(digest.change_label(50, 0), "new this week")

    def test_position_lower_is_better(self):
        # Position dropped from 13.1 to 12.4 -> that is an improvement.
        label = digest.change_label(12.4, 13.1, lower_is_better=True, point_delta=True)
        self.assertTrue(label.startswith("improved"))

    def test_position_declined(self):
        label = digest.change_label(14.0, 13.1, lower_is_better=True, point_delta=True)
        self.assertTrue(label.startswith("declined"))


class TestRisingQueries(unittest.TestCase):
    def test_rising_finds_gainers_and_new(self):
        risers = digest.rising_queries(
            SAMPLE_GSC["current"]["top_queries"],
            SAMPLE_GSC["prior"]["top_queries"],
        )
        names = [r["query"] for r in risers]
        # "oat milk latte austin" is new this week (not in prior) -> should appear.
        self.assertIn("oat milk latte austin", names)
        # Sorted by gain descending.
        deltas = [r["delta"] for r in risers]
        self.assertEqual(deltas, sorted(deltas, reverse=True))

    def test_rising_excludes_decliners(self):
        current = [{"query": "x", "clicks": 1, "impressions": 100, "ctr": 1.0, "position": 5.0}]
        prior = [{"query": "x", "clicks": 1, "impressions": 200, "ctr": 1.0, "position": 5.0}]
        self.assertEqual(digest.rising_queries(current, prior), [])


class TestMarkdown(unittest.TestCase):
    def setUp(self):
        self.windows = digest.date_windows(anchor=date(2026, 7, 17))
        self.md = digest.build_markdown("Corner Coffee", self.windows, SAMPLE_GSC, SAMPLE_GA4)

    def test_has_core_sections(self):
        self.assertIn("# Corner Coffee - Weekly SEO & Traffic Digest", self.md)
        self.assertIn("## Summary", self.md)
        self.assertIn("## Search performance (Google Search Console)", self.md)
        self.assertIn("## Website traffic (Google Analytics 4)", self.md)
        self.assertIn("### Rising queries", self.md)

    def test_summary_reports_click_growth(self):
        # Clicks went 1049 -> 1240, about +18.2%.
        self.assertIn("+18.2%", self.md)

    def test_no_em_dashes(self):
        # House style: no em dashes anywhere in output.
        self.assertNotIn("—", self.md)

    def test_gsc_only_mode(self):
        md = digest.build_markdown("Search Only", self.windows, SAMPLE_GSC, None)
        self.assertIn("Search performance", md)
        self.assertNotIn("Website traffic (Google Analytics 4)", md)

    def test_ga4_only_mode(self):
        md = digest.build_markdown("Traffic Only", self.windows, None, SAMPLE_GA4)
        self.assertNotIn("Search performance (Google Search Console)", md)
        self.assertIn("Website traffic", md)

    def test_footer_credit_present(self):
        self.assertIn("seo-digest", self.md)
        self.assertIn("donebydefault.com", self.md)


if __name__ == "__main__":
    unittest.main(verbosity=2)
