"""Recalculate the paired retest without a browser or any model calls."""

import csv
import hashlib
from pathlib import Path
import statistics
import unittest

from scripts.sculta_bench import summarize
from scripts.sculta_transfer import TASKS

DOCS = Path(__file__).resolve().parents[1] / "docs"
CLIENTS = ("reflexlab", "skydive")


class ConstraintResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DOCS / "data/sculta-constraints.csv").open(
            encoding="utf-8", newline=""
        ) as f:
            cls.rows = list(csv.DictReader(f))
        cls.report = (DOCS / "sculta-constraints.md").read_text(encoding="utf-8")
        cls.readme = (DOCS.parent / "README.md").read_text(encoding="utf-8")

    def test_same_schedule_and_previews(self):
        self.assertEqual(len(self.rows), 2 * len(TASKS))
        for i, task in enumerate(TASKS):
            pair = self.rows[2 * i : 2 * i + 2]
            expected = CLIENTS if i % 2 == 0 else CLIENTS[::-1]
            self.assertEqual(tuple(r["client"] for r in pair), expected)
            image = (DOCS / "images" / f"sculta-{task.name}.png").read_bytes()
            for j, r in enumerate(pair):
                self.assertEqual(
                    (int(r["order"]), r["task"]), (2 * i + j + 1, task.name)
                )
                self.assertEqual(r["outcome"], "verified")
                self.assertEqual(hashlib.sha256(image).hexdigest(), r["png_sha256"])
                self.assertRegex(r["stl_sha256"], r"^[0-9a-f]{64}$")
                steps = list(map(float, r["steps_ms"].split()))
                self.assertEqual(len(steps), (7, 8, 8)[i])
                self.assertAlmostEqual(sum(steps), float(r["task_ms"]), places=3)
                self.assertIn(f"{float(r['task_ms']):,.3f}", self.report)
                if r["client"] == "reflexlab":
                    self.assertTrue(
                        0 < float(r["solver_ms"]) <= float(r["planner_ms"]) <= steps[0]
                    )
                    self.assertEqual(r["decision_calls"], "0")
                else:
                    for k in ("planner_ms", "solver_ms", "decision_calls"):
                        self.assertEqual(r[k], "")
            self.assertEqual(pair[0]["stl_sha256"] == pair[1]["stl_sha256"], i < 2)

    def test_full_step_and_task_tables(self):
        trials = []
        for i, r in enumerate(self.rows):
            finished = r["outcome"] == "verified"
            trials.append(
                dict(
                    task=r["task"],
                    prompt=TASKS[i // 2].prompt,
                    client=r["client"],
                    success=finished,
                    grade={"pass": finished},
                    outcome=r["outcome"],
                    total_ms=float(r["task_ms"]),
                    observed_ms=float(r["task_ms"]),
                    engine_ms=float(r["engine_ms"]),
                    steps_ms=list(map(float, r["steps_ms"].split())),
                )
            )
        scores = summarize(trials, tasks=TASKS)
        self.assertEqual(scores["matched"], [t.name for t in TASKS])
        for client in CLIENTS:
            c = scores["clients"][client]
            self.assertEqual((c["attempts"], c["verified"], c["step"]["n"]), (3, 3, 23))
            steps = [s for t in trials if t["client"] == client for s in t["steps_ms"]]
            within = sum(s <= 178 for s in steps)
            self.assertEqual(within, 23 if client == "reflexlab" else 0)
            step, task = c["step"], c["task"]
            self.assertIn(
                f"3/3 | 23 | {step['mean_ms']:,.3f} | {step['p95_ms']:,.3f} | {max(steps):,.3f} | {within}/23",
                self.report,
            )
            inclusive = statistics.mean(
                sum(float(r[k]) for k in ("setup_ms", "staging_ms", "task_ms"))
                for r in self.rows
                if r["client"] == client
            )
            values = (
                task["mean_ms"],
                task["p50_ms"],
                task["p95_ms"],
                sum(steps),
                inclusive,
            )
            self.assertIn(" | ".join(f"{v:,.3f}" for v in values), self.report)
            for metric in ("mean_ms", "p95_ms"):
                self.assertIn(f"{step[metric]:,.2f} ms", self.readme)
            self.assertIn(f"{task['mean_ms'] / 1000:.3f} s", self.readme)
        a, b = (scores["clients"][k]["task"]["mean_ms"] for k in CLIENTS)
        self.assertIn(f"{b / a:.2f}×", self.report)
