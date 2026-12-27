"""Recompute the published results entirely from the six anonymous records."""

import csv
import hashlib
from pathlib import Path
from statistics import mean
import unittest

from scripts.sculta_bench import decision_usage, summarize
from scripts.sculta_composition import TASKS
from scripts.sculta_tasks import preview
from reflexlab.metrics import describe

DOCS = Path(__file__).resolve().parents[1] / "docs"
CLIENTS = ("reflexlab", "skydive")


class CompositionResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DOCS / "data/sculta-composition.csv").open(
            encoding="utf-8", newline=""
        ) as f:
            cls.rows = list(csv.DictReader(f))
        cls.doc = (DOCS / "sculta-composition.md").read_text(encoding="utf-8")
        cls.readme = (DOCS.parent / "README.md").read_text(encoding="utf-8")

    def test_schedule_prompts_and_artifacts(self):
        self.assertEqual(len(self.rows), 6)
        for i, task in enumerate(TASKS):
            self.assertIn("> " + task.prompt, self.doc)
            image = f"sculta-{task.name}.png"
            png = (DOCS / "images" / image).read_bytes()
            self.assertTrue(preview(png))
            self.assertIn(image, self.readme)
            pair = self.rows[2 * i : 2 * i + 2]
            expected = CLIENTS if i % 2 == 0 else CLIENTS[::-1]
            self.assertEqual(tuple(r["client"] for r in pair), expected)
            self.assertEqual(pair[0]["stl_sha256"], pair[1]["stl_sha256"])
            for j, r in enumerate(pair):
                self.assertEqual(
                    (int(r["order"]), r["task"]), (2 * i + j + 1, task.name)
                )
                self.assertRegex(r["stl_sha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(r["png_sha256"], hashlib.sha256(png).hexdigest())
                self.assertEqual(r["baseline_pass"], "1")
                self.assertLessEqual(float(r["max_edge_mm"]), 0.02)
                self.assertIn(r["max_edge_mm"], self.doc)
                self.assertEqual(int(r["rejected_edits"]), int(i == 2 and j == 1))

    def test_pooled_and_individual_steps(self):
        trials = []
        for i, r in enumerate(self.rows):
            steps = list(map(float, r["steps_ms"].split()))
            total = float(r["task_ms"])
            self.assertAlmostEqual(sum(steps), total, places=3)
            self.assertEqual(len(steps), 10 if i < 2 else 11)
            self.assertEqual(r["outcome"], "verified")
            stats = describe(steps)
            self.assertIn(
                f"{len(steps)} | {stats['mean_ms']:,.3f} | {stats['p95_ms']:,.3f} | {total:,.3f}",
                self.doc,
            )
            trace = None
            if r["client"] == "reflexlab":
                calls = list(map(float, r["decision_ms"].split()))
                self.assertEqual(len(calls), int(r["decision_calls"]))
                self.assertEqual(len(calls), int(r["accepted"]))
                self.assertTrue(
                    0 < float(r["solver_ms"]) <= float(r["planner_ms"]) <= steps[0]
                )
                self.assertLessEqual(sum(calls), float(r["planner_ms"]))
                trace = dict(
                    decision_calls=len(calls),
                    decisions=[dict(accepted=True) for _ in calls],
                )
                self.assertIn(
                    f"{r['planner_ms']} | {r['solver_ms']} | {len(calls)} | {r['decision_ms'] or '—'}",
                    self.doc,
                )
            else:
                for k in (
                    "decision_calls",
                    "accepted",
                    "decision_ms",
                    "planner_ms",
                    "solver_ms",
                ):
                    self.assertEqual(r[k], "")
            trials.append(
                dict(
                    task=r["task"],
                    client=r["client"],
                    prompt=TASKS[i // 2].prompt,
                    success=True,
                    grade={"pass": True},
                    outcome=r["outcome"],
                    steps_ms=steps,
                    total_ms=total,
                    observed_ms=float(r["observed_ms"]),
                    engine_ms=float(r["engine_ms"]),
                    planner=trace,
                )
            )
        self.assertEqual(
            decision_usage(trials),
            dict(
                attempts=3,
                interventions=1,
                task_intervention_rate=1 / 3,
                decision_calls=1,
                accepted=1,
            ),
        )
        scores = summarize(trials, tasks=TASKS)
        self.assertEqual(scores["matched"], [t.name for t in TASKS])
        for client in CLIENTS:
            c = scores["clients"][client]
            self.assertEqual((c["verified"], c["attempts"], c["step"]["n"]), (3, 3, 32))
            step, task = c["step"], c["task"]
            pooled = [x for r in trials if r["client"] == client for x in r["steps_ms"]]
            self.assertEqual(step["p95_ms"], sorted(pooled)[30])
            count = sum(n <= 178 for n in pooled)
            self.assertIn(
                f"3/3 | {step['mean_ms']:,.3f} | {step['p95_ms']:,.3f} | {max(pooled):,.3f} | {count}/32",
                self.doc,
            )
            inclusive = mean(
                sum(float(r[k]) for k in ("setup_ms", "staging_ms", "task_ms"))
                for r in self.rows
                if r["client"] == client
            )
            self.assertIn(
                " | ".join(
                    f"{v:,.3f}"
                    for v in (task["mean_ms"], task["p50_ms"], sum(pooled), inclusive)
                ),
                self.doc,
            )
            for metric in ("mean_ms", "p95_ms"):
                self.assertIn(f"{step[metric]:,.2f} ms", self.readme)
            self.assertIn(f"{task['mean_ms'] / 1000:.3f} s", self.readme)
        a, b = (scores["clients"][k]["task"]["mean_ms"] for k in CLIENTS)
        self.assertIn(f"{b / a:.2f}×", self.doc)
