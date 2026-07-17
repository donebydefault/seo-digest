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


class TestCellSanitization(unittest.TestCase):
    def test_neutralizes_html_injection(self):
        out = digest._cell('<img src=x onerror="alert(document.cookie)">')
        self.assertNotIn("<img", out)
        self.assertNotIn("<", out)
        self.assertIn("&lt;img", out)

    def test_removes_pipe(self):
        self.assertNotIn("|", digest._cell("brand | tagline"))

    def test_flattens_newlines_and_controls(self):
        self.assertEqual(digest._cell("a\nb\tc"), "a b c")

    def test_defangs_markdown_link_and_code(self):
        out = digest._cell("[click](javascript:alert(1))`x`")
        self.assertNotIn("[", out)
        self.assertNotIn("`", out)

    def test_empty_becomes_dash(self):
        self.assertEqual(digest._cell(""), "-")

    def test_injection_does_not_reach_markdown_raw(self):
        payload = '<img src=x onerror=alert(1)>'
        gsc = {
            "current": {
                "totals": {"clicks": 5, "impressions": 100, "ctr": 5.0, "position": 3.0},
                "top_queries": [{"query": payload, "clicks": 5, "impressions": 100, "ctr": 5.0, "position": 3.0}],
                "top_pages": [],
            },
            "prior": {"totals": {"clicks": 4, "impressions": 90, "ctr": 4.4, "position": 3.2},
                      "top_queries": [], "top_pages": []},
        }
        md = digest.build_markdown("X", digest.date_windows(anchor=date(2026, 7, 17)), gsc, None)
        self.assertNotIn("<img", md)
        self.assertIn("&lt;img", md)


class TestZeroDataDirection(unittest.TestCase):
    def test_lost_all_data_is_not_improved(self):
        # Current week empty (position 0), prior had data -> must not say "improved".
        label = digest.change_label(0.0, 13.1, lower_is_better=True, point_delta=True, zero_is_missing=True)
        self.assertEqual(label, "no data yet")

    def test_new_site_first_ranking_is_not_declined(self):
        label = digest.change_label(12.4, 0.0, lower_is_better=True, point_delta=True, zero_is_missing=True)
        self.assertEqual(label, "no data yet")

    def test_fmt_position_zero_is_na(self):
        self.assertEqual(digest._fmt_position(0), "n/a")
        self.assertEqual(digest._fmt_position(12.4), "12.4")

    def test_no_negative_zero_percent(self):
        # A tiny negative change must not render "-0.0%".
        self.assertEqual(digest.change_label(999.9, 1000.0), "no change")


class TestSectionDateRanges(unittest.TestCase):
    def test_each_section_shows_its_own_window(self):
        w = digest.date_windows(anchor=date(2026, 7, 17))
        md = digest.build_markdown("X", w, SAMPLE_GSC, SAMPLE_GA4)
        self.assertIn(w["gsc_current_end"], md)   # GSC window
        self.assertIn(w["ga4_current_end"], md)   # GA4 window (3 days later)
        self.assertNotEqual(w["gsc_current_end"], w["ga4_current_end"])


class TestConfigIntCoercion(unittest.TestCase):
    def test_helpers(self):
        from seo_digest.config import ConfigError, _int_field
        self.assertEqual(_int_field(None, "x", 7), 7)
        self.assertEqual(_int_field("5", "x", 0), 5)
        self.assertEqual(_int_field(5, "x", 0), 5)
        for bad in ("abc", 7.9, True):
            with self.assertRaises(ConfigError):
                _int_field(bad, "x", 0)


class TestEmailParser(unittest.TestCase):
    def test_keeps_all_dash_data_row(self):
        from seo_digest.email_send import _markdown_to_basic_html
        md = "| Query | Clicks |\n| --- | --: |\n| - | - |\n"
        html = _markdown_to_basic_html(md)
        # Header row + one data row survive; only the separator is dropped.
        self.assertEqual(html.count("<tr>"), 2)

    def test_escapes_html_in_cells(self):
        from seo_digest.email_send import _markdown_to_basic_html
        html = _markdown_to_basic_html("| <b>x</b> | 1 |\n| --- | --- |\n")
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("&lt;b&gt;", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
