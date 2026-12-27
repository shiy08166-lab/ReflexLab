import csv
import unittest
from xml.etree import ElementTree

from scripts import benchmark_table as table
from scripts.summarize_drag import summarize


class BenchmarkTableTests(unittest.TestCase):
    def test_published_versions_match_data(self):
        svg = table.render()
        ElementTree.fromstring(svg)
        self.assertEqual(table.CHART.read_text(encoding="utf-8"), svg)
        readme = (table.DOCS.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn(table.text_table(), readme)

    def test_first_attempts_and_stops(self):
        path = table.DOCS / "data/desktop-drag-rematch.csv"
        with path.open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        report = summarize(rows)
        self.assertEqual(report["attempts"], 9)
        self.assertEqual(report["matched_groups"], 0)
        for name, r in report["clients"].items():
            self.assertEqual(r["verified"], 0 if name == "sky" else 3)
            self.assertIsNone(r["matched"]["task"]["mean_ms"])
        self.assertEqual(report["clients"]["sky"]["all_verified"]["task"]["n"], 0)

    def test_matched_browser_timings_and_unranked_drag(self):
        (
            takeover,
            similar,
            first,
            rapid,
            focus,
            stability,
            hard,
            ordered,
            drag,
            pointer,
            adaptive,
            standard,
        ) = table.sections()
        self.assertEqual(takeover[1], table.HISTORICAL)
        self.assertEqual(takeover[2:4], (10, 9))
        self.assertEqual(takeover[4][0], (10, 9, 10))
        self.assertEqual(takeover[4][1], (132.682, 136.181, 2780.135))
        self.assertEqual(takeover[4][2], (165.330, 175.924, 6420.803))
        self.assertEqual(takeover[4][3], (398.047, 408.543, 8340.404))
        self.assertEqual(takeover[4][4], (393.248, 406.678, 8528.173))
        self.assertEqual(similar[1], table.SUPPLEMENT)
        self.assertEqual(similar[2:4], (10, 9))
        self.assertEqual(similar[4][0], (9, 10, 10))
        self.assertEqual(similar[4][1], (128.255, 129.497, 3137.198))
        self.assertEqual(similar[4][2], (171.761, 170.615, 6420.803))
        self.assertEqual(similar[4][3], (384.764, 388.492, 9411.595))
        self.assertEqual(similar[4][4], (371.3, 386.355, 8528.173))
        for group, step, p95, task, median in (
            (
                first,
                (130.914, 133.942),
                (172.092, 164.512),
                (392.743, 401.825),
                (399.4305, 400.894),
            ),
            (
                rapid,
                (133.992, 132.158),
                (182.357, 191.289),
                (401.977, 396.475),
                (399.5195, 398.6525),
            ),
            (
                focus,
                (1471.409, 1476.095),
                (1563.07, 1548.672),
                (4414.226, 4428.286),
                (4428.374, 4427.796),
            ),
        ):
            self.assertEqual(group[1], table.HISTORICAL)
            self.assertEqual(group[2:4], (10, 10))
            self.assertEqual(group[4][0], (10, 10, 10))
            self.assertEqual(group[4][1], (*step, 2894.395))
            self.assertEqual(group[4][2], (*p95, 6909.295))
            self.assertEqual(group[4][3], (*task, 8683.185))
            self.assertEqual(
                tuple(round(x, 4) for x in group[4][4]), (*median, 7386.7655)
            )
        text = table.text_table()
        self.assertNotIn("Not run", text)
        self.assertEqual(text.count("(historical)"), 20)
        self.assertEqual(text.count("(later session)"), 5)
        self.assertEqual(hard[2], 3)
        self.assertEqual(stability[2:4], (10, 7))
        self.assertEqual(stability[4][0], (8, 8, 10))
        self.assertEqual(stability[4][3], (4958.335, 4972.726, 9445.42))
        self.assertEqual(hard[4][0], (3, 3, 3))
        self.assertEqual(hard[4][4], (4898.698, 4890.77, 8031.385))
        self.assertEqual(ordered[4][4], (4928.435, 4964.457, 7909.371))
        self.assertEqual(ordered[3], 3)
        self.assertEqual(ordered[4][0], (3, 3, 3))
        self.assertEqual(ordered[4][1], (1618.708, 1653.753, 6095.044))
        self.assertEqual(ordered[4][2], (1736.057, 1736.786, 33909.905))
        self.assertEqual(ordered[4][3], (4856.123, 4961.259, 18285.133))
        self.assertEqual(drag[4][1], (1638.243, 1653.83, None))
        self.assertEqual(drag[4][2], (1740.921, 1692.638, None))
        self.assertEqual(drag[4][3], (4914.73, 4961.491, None))
        self.assertEqual([pointer[3], adaptive[3], standard[3]], [6, 6, 4])
        self.assertEqual(standard[4][0], (5, 6, 5))
        self.assertEqual(standard[4][3], (5755.87, 6864.868, 23716.154))

    def test_standard_csv_files_keep_the_same_reflexlab_rounds(self):
        def records(name):
            path = table.DOCS / f"data/desktop-drag-{name}.csv"
            with path.open(newline="", encoding="utf-8") as source:
                return list(csv.DictReader(source))

        previous = records("stability")
        pairs = records("focus")
        rapid = records("speed")
        first = records("first")
        self.assertEqual(
            [(r["group"], r["client"]) for r in first],
            [(r["group"], r["client"]) for r in rapid],
        )
        self.assertTrue(all(r["crossings"] == "3" for r in first))
        self.assertEqual(
            [
                (r["client"], r["group"], i, r[f"step{i}_ms"])
                for r in first
                for i in range(1, 4)
                if float(r[f"step{i}_ms"]) > 178
            ],
            [("swift", "08-sea", 1, "179.257")],
        )
        self.assertEqual(
            [(r["group"], r["client"]) for r in rapid],
            [(r["group"], r["client"]) for r in pairs],
        )
        self.assertTrue(all(r["crossings"] == "3" for r in rapid))
        missed = [
            (r["client"], r["group"], i)
            for r in rapid
            for i in range(1, 4)
            if float(r[f"step{i}_ms"]) > 178
        ]
        self.assertEqual(
            missed,
            [
                ("codex", "04-tree", 1),
                ("swift", "06-sea", 1),
                ("swift", "07-reef", 1),
                ("codex", "08-sea", 1),
            ],
        )
        self.assertEqual([r["client"] for r in pairs], ["swift", "codex"] * 10)
        self.assertTrue(all(r["crossings"] == "3" for r in pairs))
        earlier = [r["group"] for r in previous if r["client"] == "sky"]
        self.assertEqual(
            [r["group"] for r in pairs], [g for g in earlier for _ in range(2)]
        )

    def test_similar_names_count_the_pause_without_timing_it(self):
        def records(stem):
            path = table.DOCS / f"data/desktop-drag-{stem}.csv"
            with path.open(newline="", encoding="utf-8") as source:
                return list(csv.DictReader(source))

        reference = [r for r in records("challenge") if r["client"] == "sky"]
        cases = [r["group"].split("-", 1)[1] for r in reference]
        self.assertEqual(cases, ["digits", "separators", "versions"])
        combined = records("similar")
        rows = combined[:20]
        sky = combined[20:]
        self.assertEqual(len(sky), 10)
        self.assertTrue(all(r["client"] == "sky" for r in sky))
        self.assertEqual([r["group"] for r in rows[::2]], [r["group"] for r in sky])
        report = summarize(combined)
        self.assertEqual(report["attempts"], 30)
        current = report["clients"]["sky"]
        self.assertEqual(current["verified"], 10)
        self.assertEqual(current["crossings"], 31)
        self.assertEqual([r["crossings"] for r in sky], ["3"] * 9 + ["4"])
        self.assertEqual(
            current["all_verified"]["full_step"],
            {"n": 30, "mean_ms": 3143.397, "p95_ms": 6732.179},
        )
        self.assertEqual(current["all_verified"]["task"]["mean_ms"], 9430.19)
        self.assertEqual(current["all_verified"]["task"]["median_ms"], 8619.682)
        self.assertEqual(
            [(r["group"], r["client"]) for r in rows],
            [
                (f"{i:02d}-{case}", client)
                for i, case in enumerate(cases * 3 + cases[:1], 1)
                for client in ("swift", "codex")
            ],
        )
        paused = [r for r in rows if r["outcome"] != "verified"]
        self.assertEqual(paused, [rows[2]])
        self.assertEqual(rows[2]["outcome"], "paused")
        self.assertEqual(rows[2]["observed_ms"], "69.670")
        self.assertEqual(rows[2]["crossings"], "0")
        self.assertTrue(
            all(
                not rows[2][k] for k in ("step1_ms", "step2_ms", "step3_ms", "total_ms")
            )
        )
        clients = summarize(rows, reflexlab_only=True)["clients"]
        for name, count, average in (("swift", 27, 128.255), ("codex", 30, 127.697)):
            client = clients[name]
            self.assertEqual(client["crossings"], count)
            summary = client["all_verified"]["full_step"]
            self.assertEqual(summary["n"], count)
            self.assertEqual(summary["mean_ms"], average)
            self.assertEqual(client["matched"]["full_step"]["n"], 27)
        steps = [
            float(r[f"step{i}_ms"])
            for r in rows
            if r["outcome"] == "verified"
            for i in (1, 2, 3)
        ]
        self.assertEqual(len(steps), 57)
        self.assertEqual(max(steps), 177.196)

    def test_takeover_retest_keeps_all_submissions_and_only_times_finishes(self):
        current = table.load_rows("desktop-drag-takeover")
        previous = table.load_rows("desktop-drag-similar")
        self.assertEqual(len(current), 20)
        self.assertEqual(
            [(r["client"], r["group"]) for r in current],
            [(r["client"], r["group"]) for r in previous[:20]],
        )
        paused = [r for r in current if r["outcome"] != "verified"]
        self.assertEqual(paused, [current[19]])
        stop = paused[0]
        self.assertEqual((stop["outcome"], stop["observed_ms"]), ("paused", "53.352"))
        self.assertEqual(stop["crossings"], "0")
        self.assertFalse(
            any(stop[k] for k in ("step1_ms", "step2_ms", "step3_ms", "total_ms"))
        )
        joined = table.with_historical_skydive(current, previous)
        self.assertEqual(joined[20:], previous[20:])
        self.assertEqual(sum(int(r["crossings"]) for r in current), 57)
        report = summarize(current, reflexlab_only=True)
        self.assertEqual(report["matched_groups"], 9)
        for key, count, mean, tail, task, median in (
            ("swift", 10, 132.934, 165.330, 398.802, 398.072),
            ("codex", 9, 136.181, 175.924, 408.543, 406.678),
        ):
            client = report["clients"][key]
            self.assertEqual((client["verified"], client["attempts"]), (count, 10))
            times = client["all_verified"]
            self.assertEqual(
                times["full_step"], {"n": 3 * count, "mean_ms": mean, "p95_ms": tail}
            )
            self.assertEqual(times["task"]["mean_ms"], task)
            self.assertEqual(times["task"]["median_ms"], median)
        self.assertEqual(
            [
                (r["order"], i, r[f"step{i}_ms"])
                for r in current
                if r["outcome"] == "verified"
                for i in (1, 2, 3)
                if float(r[f"step{i}_ms"]) > 178
            ],
            [("2", 1, "181.140")],
        )
        with self.assertRaisesRegex(ValueError, "Historical round"):
            table.with_historical_skydive(
                current, table.load_rows("desktop-drag-stability")
            )

    def test_historical_join_checks_rounds_and_preserves_order(self):
        current = table.load_rows("desktop-drag-first")
        original = table.load_rows("desktop-drag-stability")
        joined = table.with_historical_skydive(current, original)
        self.assertEqual(len(joined), 30)
        self.assertEqual(current, table.load_rows("desktop-drag-first"))
        self.assertEqual(original, table.load_rows("desktop-drag-stability"))
        self.assertEqual(summarize(joined)["matched_groups"], 10)
        alternate = [
            dict(r, group=r["group"].replace("01-sea", "01-reef")) for r in current
        ]
        with self.assertRaisesRegex(ValueError, "Historical round"):
            table.with_historical_skydive(alternate, original)

    def test_ties_and_missing_times(self):
        self.assertEqual(
            table.format_row(0, (10, 10), 10),
            (["10 / 10", "10 / 10", "Not run"], {"10 / 10"}),
        )
        self.assertEqual(table.format_row(0, (3, 3, 0), 3)[1], {"3 / 3"})
        self.assertEqual(table.format_row(1, (1, 2, None), 3)[1], set())
        self.assertEqual(table.format_row(2, (100, 55, 102), 6)[1], {"55 ms"})
        self.assertEqual(table.format_row(3, (2002, 2530, 2003), 6)[1], {"2.00 s"})
