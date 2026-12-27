"""Rebuild both score tables from the anonymized first submissions."""

import csv
import hashlib
from pathlib import Path
import unittest

from scripts.sculta_bench import summarize
from scripts.sculta_tasks import preview
from scripts.sculta_transfer import TASKS

DOCS = Path(__file__).resolve().parents[1] / "docs"
CLIENTS = ("reflexlab", "skydive")


def observation(row, task, outcome):
    ok = outcome == "verified"
    return dict(
        task=task.name,
        prompt=task.prompt,
        client=row["client"],
        success=ok,
        outcome=outcome,
        grade={"pass": ok},
        observed_ms=float(row["observed_ms"]),
        engine_ms=float(row["engine_ms"]),
        total_ms=float(row["task_ms"]) if ok else None,
        steps_ms=list(map(float, row["steps_ms"].split())) if ok else [],
    )


class TransferResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (DOCS / "data/sculta-transfer.csv").open(
            encoding="utf-8", newline=""
        ) as f:
            cls.rows = list(csv.DictReader(f))
        cls.report = (DOCS / "sculta-transfer.md").read_text(encoding="utf-8")
        cls.readme = (DOCS.parent / "README.md").read_text(encoding="utf-8")

    def test_schedule_exports_and_consistent_pairs(self):
        self.assertEqual(len(self.rows), 6)
        for i, task in enumerate(TASKS):
            pair = self.rows[2 * i : 2 * i + 2]
            self.assertIn("> " + task.prompt, self.report)
            order = CLIENTS if i % 2 == 0 else CLIENTS[::-1]
            self.assertEqual(tuple(r["client"] for r in pair), order)
            image = (DOCS / "images" / f"sculta-{task.name}.png").read_bytes()
            self.assertTrue(preview(image))
            digest = hashlib.sha256(image).hexdigest()
            self.assertIn(f"sculta-{task.name}.png", self.readme)
            self.assertIn(f"sculta-{task.name}.png", self.report)
            for j, r in enumerate(pair):
                self.assertEqual(
                    (r["task"], int(r["order"])), (task.name, 2 * i + j + 1)
                )
                if r["audited_outcome"] == "stopped":
                    self.assertEqual((r["client"], task.name), ("reflexlab", "flange"))
                    self.assertEqual(r["stop_reason"], "unsupported_instruction")
                    self.assertEqual(r["observed_ms"], "1.468")
                    self.assertIn(r["observed_ms"], self.report)
                    for k in ("steps_ms", "task_ms", "stl_sha256", "png_sha256"):
                        self.assertEqual(r[k], "")
                    continue
                self.assertEqual(r["audited_outcome"], "verified")
                self.assertEqual(r["png_sha256"], digest)
                self.assertRegex(r["stl_sha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(r["task_ms"], r["observed_ms"])
                self.assertIn(f"{float(r['task_ms']):,.3f}", self.report)
                self.assertEqual(len(r["steps_ms"].split()), (7, 8, 8)[i])
                self.assertTrue(0 < float(r["engine_ms"]) < float(r["task_ms"]))
            if i < 2:
                self.assertEqual(pair[0]["stl_sha256"], pair[1]["stl_sha256"])

    def test_audit_only_changes_saddle(self):
        raw, audited = [], []
        for i, r in enumerate(self.rows):
            task = TASKS[i // 2]
            raw.append(observation(r, task, r["raw_outcome"]))
            audited.append(observation(r, task, r["audited_outcome"]))
            if task.name == "saddle":
                self.assertEqual(
                    (r["raw_outcome"], r["audited_outcome"]), ("invalid", "verified")
                )
            else:
                self.assertEqual(raw[-1], audited[-1])
        original = summarize(raw, tasks=TASKS)
        scores = summarize(audited, tasks=TASKS)
        self.assertEqual(original["matched"], ["manifold"])
        self.assertEqual(scores["matched"], ["manifold", "saddle"])
        for i, client in enumerate(CLIENTS):
            c = scores["clients"][client]
            self.assertEqual(original["clients"][client]["verified"], 1 + i)
            self.assertEqual((c["verified"], c["attempts"]), (2 + i, 3))
            self.assertEqual(c["step"]["n"], (15, 23)[i])
            self.assertEqual(c["matched_step"]["n"], 15)
            self.assertEqual(c["matched_task"]["n"], 2)
            self.assertEqual(c["fastest"], (2, 0)[i])
            for scope in ("", "matched_"):
                steps, task = c[scope + "step"], c[scope + "task"]
                values = [
                    steps["mean_ms"],
                    steps["p95_ms"],
                    task["mean_ms"],
                    task["p50_ms"],
                    task["p95_ms"],
                ]
                self.assertIn(" | ".join(f"{v:,.3f}" for v in values), self.report)
            for metric in ("mean_ms", "p95_ms"):
                self.assertIn(f"{c['matched_step'][metric]:,.2f} ms", self.readme)
        a, b = (scores["clients"][c]["matched_task"]["mean_ms"] for c in CLIENTS)
        self.assertIn(f"{b / a:.2f}×", self.report)
