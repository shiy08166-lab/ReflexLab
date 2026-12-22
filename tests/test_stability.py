import unittest
from reflexlab.stability import summarize


class StabilityTests(unittest.TestCase):
    def test_failed_attempt(self):
        rows = [{"ok": True, "evidence": {"response_ms": 5, "decision_ms": 1}}]
        reports = [dict(steps=rows, workflow_ok=True, total_ms=10),
                   dict(steps=[dict(ok=False, evidence={"decision_ms": 2})],
                        workflow_ok=False, total_ms=30)]
        result = summarize(reports)
        self.assertEqual(result["success_rate"], 0.5)
        self.assertEqual(result["response_ms"]["n"], 1)
        self.assertEqual(result["decision_ms"]["p95_ms"], 2)
        self.assertEqual(result["total_ms"]["mean_ms"], 20)

    def test_empty(self):
        with self.assertRaises(ValueError):
            summarize([])
