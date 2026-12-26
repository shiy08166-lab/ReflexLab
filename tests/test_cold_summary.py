"""Small offline examples for the cold-browser comparison, with no client setup."""

import csv
import unittest

from scripts.summarize_cold import CLIENTS, COLUMNS, DEFAULT, stats, summarize


def example(client, site="example", outcome="verified", series="main"):
    row = {
        "client": client,
        "site": site,
        "series": series,
        "outcome": outcome,
        "round": "1",
    }
    row.update({name: "10" if outcome == "verified" else "" for name in COLUMNS})
    if outcome == "verified":
        row["total_ms"] = "90"
    return row


class ColdSummaryTests(unittest.TestCase):
    def test_only_common_successes_contribute_times(self):
        rows = [example(c) for c in CLIENTS]
        rows.extend(
            example(c, "second", "failed" if c == "sky" else "verified")
            for c in CLIENTS
        )
        rows[-2].update(landing_ms="420", total_ms="500")
        data = summarize(rows)["main"]
        self.assertEqual(data["matched_groups"], 1)
        self.assertEqual(data["clients"]["sky"]["success_rate"], 0.5)
        self.assertEqual(data["clients"]["codex"]["verified"], 2)
        for client in data["clients"].values():
            result = client["matched"]
            self.assertEqual(result["total_ms"]["mean_ms"], 90)
            self.assertEqual(result["all_pages_ms"]["mean_ms"], 40)
            self.assertEqual(result["operation_ms"]["mean_ms"], 30)
            self.assertEqual(result["after_submit_ms"]["mean_ms"], 60)
            self.assertEqual(result["operation_step"]["p95_ms"], 10)
            self.assertEqual(result["full_step"]["p95_ms"], 20)

    def test_no_matched_times_and_separate_series(self):
        rows = [example(c, outcome="landing_error") for c in CLIENTS]
        rows.extend(example(c, series="repeat") for c in CLIENTS)
        data = summarize(rows)
        self.assertEqual(data["repeat"]["matched_groups"], 1)
        self.assertEqual(data["main"]["matched_groups"], 0)
        missing = data["main"]["clients"]["swift"]["matched"]["total_ms"]
        self.assertEqual(missing["n"], 0)
        self.assertIsNone(missing["mean_ms"])
        self.assertIsNone(missing["p95_ms"])

    def test_invalid_intervals_and_incomplete_groups(self):
        good = [example(c) for c in CLIENTS]
        for rows in ([], good[:2], [*good, good[0]]):
            with self.assertRaises(ValueError):
                summarize(rows)
        for change in (
            {"browser_ms": "nan"},
            {"browser_ms": "-1"},
            {"filter_page_ms": ""},
            {"total_ms": "0"},
            {"total_ms": "inf"},
            {"outcome": "timeout"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                summarize([*good[:2], good[2] | change])

    def test_target_includes_page_time_and_excludes_launch(self):
        rows = [example(c) for c in CLIENTS]
        for row in rows:
            row.update(
                browser_ms="750",
                search_operation_ms="2.125",
                search_page_ms="175.875",
                filter_operation_ms="178",
                filter_page_ms="0.001",
                total_ms="1146.001",
            )
        result = summarize(rows)["main"]["clients"]["swift"]["matched"]
        self.assertEqual(result["page_per_step"]["p95_ms"], 175.875)
        self.assertEqual(result["full_step"]["p95_ms"], 178.001)
        self.assertEqual(result["full_step"]["at_most_178_ms"], 2)
        self.assertEqual(result["full_step"]["n"], 3)

    def test_p95_nearest_rank(self):
        self.assertEqual(stats(range(1, 21))["p95_ms"], 19)
        self.assertEqual(stats([5, 1, 3])["p95_ms"], 5)

    def test_adaptive_series(self):
        path = DEFAULT.with_name("catalog-readiness.csv")
        with path.open(encoding="utf-8", newline="") as f:
            series = summarize(csv.DictReader(f))["primary"]
        self.assertEqual(series["matched_groups"], 6)
        for name, expected_mean in zip(CLIENTS, [1280.922, 1261.189, 5425.743]):
            client = series["clients"][name]
            self.assertEqual((client["attempts"], client["verified"]), (6, 6))
            full = client["matched"]["full_step"]
            self.assertEqual(full["n"], 18)
            self.assertEqual(full["at_most_178_ms"], 0)
            self.assertAlmostEqual(full["mean_ms"], expected_mean, delta=0.002)

    def test_native_pointer_series(self):
        path = DEFAULT.with_name("catalog-pointer.csv")
        with path.open(encoding="utf-8", newline="") as f:
            series = summarize(csv.DictReader(f))["primary"]
        self.assertEqual(series["matched_groups"], 6)
        for name, mean, tail, total in [
            ("swift", 1470.273, 3142.000, 9598.340),
            ("codex", 1404.723, 2278.416, 9340.008),
            ("sky", 4879.526, 16665.135, 20394.679),
        ]:
            with self.subTest(client=name):
                client = series["clients"][name]
                self.assertEqual((client["attempts"], client["verified"]), (6, 6))
                matched = client["matched"]
                full = matched["full_step"]
                self.assertEqual((full["n"], full["at_most_178_ms"]), (18, 0))
                self.assertAlmostEqual(full["mean_ms"], mean, delta=0.002)
                self.assertAlmostEqual(full["p95_ms"], tail, delta=0.002)
                self.assertAlmostEqual(matched["total_ms"]["mean_ms"], total, delta=0.002)

    def test_published_series(self):
        with DEFAULT.open(encoding="utf-8", newline="") as f:
            report = summarize(csv.DictReader(f))
        self.assertEqual(set(report), {"primary", "validation"})
        for name, attempts, expected, shared in [
            ("primary", 6, [5, 6, 5], 4),
            ("validation", 3, [3, 3, 3], 3),
        ]:
            series = report[name]
            self.assertEqual(series["matched_groups"], shared)
            for key, wins in zip(CLIENTS, expected):
                client = series["clients"][key]
                self.assertEqual(client["attempts"], attempts)
                self.assertEqual(client["verified"], wins)
                self.assertEqual(client["matched"]["total_ms"]["n"], shared)
                self.assertEqual(client["matched"]["full_step"]["n"], shared * 3)
