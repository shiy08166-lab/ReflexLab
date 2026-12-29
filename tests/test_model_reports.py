"""Replay synthetic receipts with the same clocks as desktop model tasks."""

import json
from pathlib import Path
import tempfile
import unittest

from scripts.summarize_models import receipt, summarize


class ModelReports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.task = dict(
            id="0123456789abcdef",
            phase="done",
            plan=dict(count=2, query="private text"),
            models=dict(policy="adaptive", planner_requests=1, decision_requests=0),
            steps=[
                dict(elapsed_ms=t, decision=dict(source="local", accepted=True))
                for t in [55, 83]
            ],
            total_ms=138.1,
        )

    def save(self, task, filename="raw.json"):
        p = self.root / filename
        p.write_text(json.dumps(task))
        return p

    def test_background_time_is_counted_once(self):
        path = self.save(self.task)
        missing = summarize([receipt(path)])
        self.assertEqual(missing["missing_planner_timings"], 1)
        self.assertIsNone(missing["settled_ms"]["mean_ms"])
        for end in (60, 335.2):
            self.save(dict(task_id=self.task["id"], planner_end_ms=end), "planner.json")
            result = summarize([receipt(path)])
            self.assertEqual(result["verified_step_ms"]["mean_ms"], 69)
            self.assertEqual(result["verified_step_ms"]["p95_ms"], 83)
            self.assertEqual(result["task_ms"]["mean_ms"], 138.1)
            self.assertEqual(result["settled_ms"]["mean_ms"], max(138.1, end))
            self.assertEqual(result["planner_task_rate"], 1)
            self.assertEqual(result["decision_request_rate"], 0)
            self.assertNotIn("private text", json.dumps(result))

    def test_planner_outcomes_are_separate_from_verified_tasks(self):
        path = self.save(self.task)
        unknown = summarize([receipt(path)])
        self.assertEqual(unknown["planner_unknown"], 1)
        self.assertEqual(unknown["planner_failed"], 0)
        self.task["models"]["planner_state"] = "running"
        for status in ("ready", "failed"):
            self.save(
                dict(task_id=self.task["id"], planner_state=status, planner_end_ms=141),
                "planner.json",
            )
            result = summarize([receipt(path)])
            self.assertEqual(result["success_rate"], 1.0)
            self.assertEqual(result["planner_requests"], 1)
            self.assertEqual(result["planner_ready"], int(status == "ready"))
            self.assertEqual(result["planner_failed"], int(status == "failed"))
            self.assertEqual(result["planner_unknown"], 0)

    def test_early_serial_and_failed_attempts(self):
        self.task["models"] = dict(planner_requests=1, decision_requests=2)
        for s in self.task["steps"]:
            s["decision"].pop("source")
        success = receipt(self.save(self.task))
        self.task.update(
            id="fedcba9876543210", phase="failed", steps=[], total_ms=55000
        )
        self.task["models"]["decision_requests"] = 1
        failed = receipt(self.save(self.task))
        result = summarize([success, failed])
        self.assertEqual(result["success_rate"], 0.5)
        self.assertEqual(result["planner_unknown"], 2)
        self.assertEqual(result["verified_step_ms"]["n"], 2)
        self.assertEqual(result["task_ms"]["p95_ms"], 55000)
        self.assertEqual(result["decision_request_rate"], 0.75)
        self.assertEqual(result["model_share_of_verified_steps"], 1)
        self.assertIsNone(summarize([failed])["verified_step_ms"]["mean_ms"])

    def test_app_layout_and_guardrails(self):
        path = self.save(self.task, self.task["id"] + ".json")
        (self.root / "planning").mkdir()
        self.save(
            dict(task_id=self.task["id"], planner_end_ms=181), "planning/" + path.name
        )
        row = receipt(path)
        self.assertEqual(row["settled_ms"], 181)
        with self.assertRaises(ValueError):
            summarize([row, row])
        with self.assertRaises(ValueError):
            summarize([row, row | {"id": "fedcba9876543210", "policy": "serial"}])
        self.save(dict(task_id="wrong", planner_end_ms=1), "planning/" + path.name)
        with self.assertRaises(ValueError):
            receipt(path)
        for bad in (
            {"id": "not-a-task"},
            {"total_ms": 1},
            {"total_ms": float("nan")},
            {"phase": "running"},
        ):
            with self.assertRaises(ValueError):
                receipt(self.save(self.task | bad))
