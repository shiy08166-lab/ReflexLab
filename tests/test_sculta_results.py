"""The public table must agree with the published measurements and preview files."""

import csv
import hashlib
from pathlib import Path
import unittest

from scripts.sculta_bench import summarize
from scripts.sculta_tasks import TASKS, preview

DOCS = Path(__file__).resolve().parents[1] / "docs"


class PublishedScultaResults(unittest.TestCase):
    def test_identical_files_and_paired_schedule(self):
        with (DOCS / "data/sculta-modeling.csv").open(
            encoding="utf-8", newline=""
        ) as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 6)
        report = (DOCS / "sculta.md").read_text(encoding="utf-8")
        observations = []
        for i, task in enumerate(TASKS):
            self.assertIn(task.prompt, report)
            a, b = rows[2 * i : 2 * i + 2]
            self.assertEqual((a["client"], b["client"]), ("reflexlab", "skydive"))
            for digest in ("stl_sha256", "png_sha256"):
                self.assertRegex(a[digest], r"^[0-9a-f]{64}$")
                self.assertEqual(a[digest], b[digest])
            image = (DOCS / "images" / f"sculta-{task.name}.png").read_bytes()
            self.assertTrue(preview(image))
            self.assertEqual(hashlib.sha256(image).hexdigest(), a["png_sha256"])
            for row in (a, b):
                self.assertEqual(row["task"], task.name)
                self.assertEqual(row["order"], str(len(observations) + 1))
                self.assertEqual(row["outcome"], "verified")
                task_ms = float(row["task_ms"])
                engine_ms = float(row["engine_ms"])
                self.assertTrue(0 < engine_ms < task_ms)
                self.assertIn(f"{task_ms:,.3f}", report)
                observations.append(
                    dict(
                        client=row["client"],
                        task=task.name,
                        prompt=task.prompt,
                        outcome=row["outcome"],
                        success=True,
                        grade={"pass": True},
                        steps_ms=list(map(float, row["steps_ms"].split())),
                        engine_ms=engine_ms,
                        total_ms=task_ms,
                        observed_ms=task_ms,
                    )
                )
        summary = summarize(observations)
        self.assertEqual(len(summary["matched"]), 3)
        for actor, total, median, step, tail in (
            ("reflexlab", 205.740, 186.370, 56.111, 76.518),
            ("skydive", 9352.015, 7880.289, 2550.550, 4711.711),
        ):
            client = summary["clients"][actor]
            self.assertEqual((client["attempts"], client["verified"]), (3, 3))
            self.assertEqual(client["task"]["mean_ms"], total)
            self.assertEqual(client["task"]["p50_ms"], median)
            self.assertEqual(client["step"]["n"], 11)
            self.assertEqual(client["step"]["mean_ms"], step)
            self.assertEqual(client["step"]["p95_ms"], tail)
            for num in (total, median, step, tail):
                self.assertIn(f"{num:,.3f}", report)
