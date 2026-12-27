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
        self.assertEqual(similar[2:4], (10, 9))
        self.assertEqual(similar[4][0], (9, 10))
        self.assertEqual(similar[4][1], (128.255, 129.497))
        self.assertEqual(similar[4][2], (171.761, 170.615))
        self.assertEqual(similar[4][3], (384.764, 388.492))
        self.assertEqual(similar[4][4], (371.3, 386.355))
        self.assertEqual(first[2:4], (10, 10))
        self.assertEqual(first[4][0], (10, 10))
        self.assertEqual(first[4][1], (130.914, 133.942))
        self.assertEqual(first[4][2], (172.092, 164.512))
        self.assertEqual(first[4][3], (392.743, 401.825))
        self.assertEqual(tuple(round(x, 4) for x in first[4][4]), (399.4305, 400.894))
        self.assertEqual(rapid[2:4], (10, 10))
        self.assertEqual(rapid[4][0], (10, 10))
        self.assertEqual(rapid[4][1], (133.992, 132.158))
        self.assertEqual(rapid[4][2], (182.357, 191.289))
        self.assertEqual(rapid[4][3], (401.977, 396.475))
        self.assertEqual(tuple(round(x, 4) for x in rapid[4][4]), (399.5195, 398.6525))
        self.assertEqual(focus[2:4], (10, 10))
        self.assertEqual(focus[4][0], (10, 10))
        self.assertEqual(focus[4][1], (1471.409, 1476.095))
        self.assertEqual(focus[4][2], (1563.07, 1548.672))
        self.assertEqual(focus[4][3], (4414.226, 4428.286))
        self.assertEqual(focus[4][4], (4428.374, 4427.796))
        self.assertEqual(table.text_table().count("Not run"), 20)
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

    def test_window_retest_uses_the_previous_orders_without_reusing_sky(self):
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
        rows = records("similar")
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
            all(not rows[2][k] for k in ("step1_ms", "step2_ms", "step3_ms", "total_ms"))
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

    def test_ties_and_missing_times(self):
        self.assertEqual(
            table.format_row(0, (10, 10), 10),
            (["10 / 10", "10 / 10", "Not run"], {"10 / 10"}),
        )
        self.assertEqual(table.format_row(0, (3, 3, 0), 3)[1], {"3 / 3"})
        self.assertEqual(table.format_row(1, (1, 2, None), 3)[1], set())
        self.assertEqual(table.format_row(2, (100, 55, 102), 6)[1], {"55 ms"})
        self.assertEqual(table.format_row(3, (2002, 2530, 2003), 6)[1], {"2.00 s"})
