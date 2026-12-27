"""Check both sets of matched timings without a model or browser."""

import csv
from hashlib import sha256
from pathlib import Path
from statistics import mean
import unittest

from reflexlab.metrics import describe
from scripts.sculta_bench import summarize
from scripts.sculta_composition import TASKS

DOCS = Path(__file__).resolve().parents[1] / "docs"


def read_rows(name):
    with (DOCS / "data" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def display(*values):
    return " | ".join(f"{x:,.3f}" for x in values)


class LocalResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = read_rows("sculta-composition.csv")
        cls.rows = read_rows("sculta-local-decisions.csv")
        cls.doc = (DOCS / "sculta-local-decisions.md").read_text(encoding="utf-8")
        cls.front = (DOCS.parent / "README.md").read_text(encoding="utf-8")

    def test_six_matched_exports_and_individual_targets(self):
        self.assertEqual(len(self.rows), 6)
        for i, (a, b) in enumerate(zip(self.old, self.rows, strict=True)):
            for k in (
                "order",
                "client",
                "task",
                "stl_sha256",
                "png_sha256",
                "outcome",
                "baseline_pass",
            ):
                self.assertEqual(a[k], b[k])
            self.assertEqual((int(b["order"]), b["task"]), (i + 1, TASKS[i // 2].name))
            self.assertEqual((b["outcome"], b["baseline_pass"]), ("verified", "1"))
            png = (DOCS / "images" / f"sculta-{b['task']}.png").read_bytes()
            self.assertEqual(b["png_sha256"], sha256(png).hexdigest())
            self.assertLessEqual(float(b["max_edge_mm"]), 0.02)
            steps = list(map(float, b["steps_ms"].split()))
            stats = describe(steps)
            self.assertEqual(stats["n"], 10 if i < 2 else 11)
            self.assertEqual(stats["p95_ms"], max(steps))
            self.assertAlmostEqual(sum(steps), float(b["task_ms"]), places=3)
            ok = stats["mean_ms"] <= 178 and stats["p95_ms"] <= 178
            self.assertEqual(ok, b["client"] == "reflexlab")
            cells = display(stats["mean_ms"], stats["p95_ms"], float(b["task_ms"]))
            self.assertIn(
                f"{len(steps)} | {cells} | {'Pass' if ok else 'Miss'}", self.doc
            )
        self.assertEqual(
            [int(b["rejected_edits"]) for b in self.rows], [0, 0, 0, 0, 0, 1]
        )

    def test_decisions_prediction_and_overhead(self):
        rl = [r for r in self.rows if r["client"] == "reflexlab"]
        self.assertEqual(
            sum(int(r["decision_calls"]) for r in self.old if r["decision_calls"]), 1
        )
        self.assertEqual([int(r["semantic_hits"]) for r in rl], [1, 0, 0])
        for r in rl:
            for k in ("cache_hits", "cache_misses", "decision_calls", "accepted"):
                self.assertEqual(r[k], "0")
            self.assertFalse(r["decision_ms"])
            plan, predict, stock, overlap = (
                float(r[k])
                for k in ("planner_ms", "prediction_ms", "read_stock_ms", "overlap_ms")
            )
            self.assertTrue(0 <= overlap <= min(predict, stock))
            self.assertLessEqual(predict + stock - overlap, plan + 0.002)
            self.assertLessEqual(plan, float(r["steps_ms"].split()[0]))
            self.assertIn(
                display(plan, predict, stock, overlap)
                + f" | {r['semantic_hits']} | 0 | 0",
                self.doc,
            )
        desktop = [r for r in self.rows if r["client"] == "skydive"]
        for r in desktop:
            self.assertTrue(
                all(
                    r[k] == ""
                    for k in (
                        "decision_calls",
                        "semantic_hits",
                        "cache_hits",
                        "overlap_ms",
                    )
                )
            )
            self.assertGreater(int(r["background_checks"]), 0)
            self.assertLessEqual(float(r["observer_max_ms"]), float(r["observer_ms"]))
        observer = sum(float(r["observer_ms"]) for r in desktop)
        self.assertIn(f"{observer:.2f} ms", self.doc)

    def test_rebuild_pooled_and_historical_tables(self):
        rows = []
        for i, r in enumerate(self.rows):
            rows.append(
                dict(
                    task=r["task"],
                    prompt=TASKS[i // 2].prompt,
                    client=r["client"],
                    success=True,
                    grade={"pass": True},
                    outcome=r["outcome"],
                    steps_ms=list(map(float, r["steps_ms"].split())),
                    engine_ms=float(r["engine_ms"]),
                    total_ms=float(r["task_ms"]),
                    observed_ms=float(r["observed_ms"]),
                )
            )
        scores = summarize(rows, tasks=TASKS)
        self.assertEqual(scores["matched"], [t.name for t in TASKS])
        clients = scores["clients"]
        for client, c in clients.items():
            a, b = c["step"], c["task"]
            self.assertEqual((c["verified"], a["n"]), (3, 32))
            xs = [t for r in rows if r["client"] == client for t in r["steps_ms"]]
            count = sum(v <= 178 for v in xs)
            entry = (
                display(a["mean_ms"], a["p95_ms"])
                + f" | {count}/32 | "
                + display(b["mean_ms"], b["p50_ms"], sum(xs))
            )
            self.assertIn(entry, self.doc)
            for v in (a["mean_ms"], a["p95_ms"]):
                self.assertIn(f"{v:,.2f} ms", self.front)
            self.assertIn(f"{b['mean_ms'] / 1000:.3f} s", self.front)
            inclusive = mean(
                sum(float(r[k]) for k in ("task_ms", "setup_ms", "staging_ms"))
                for r in self.rows
                if r["client"] == client
            )
            self.assertIn(f"{inclusive:,.3f}", self.doc)
        ratio = (
            clients["skydive"]["task"]["mean_ms"]
            / clients["reflexlab"]["task"]["mean_ms"]
        )
        self.assertIn(f"{ratio:.2f}×", self.doc)
        for task in TASKS:
            values = [
                float(r["task_ms"])
                for client in ("reflexlab", "skydive")
                for group in (self.old, self.rows)
                for r in group
                if (r["task"], r["client"]) == (task.name, client)
            ]
            self.assertIn(display(*values), self.doc)
