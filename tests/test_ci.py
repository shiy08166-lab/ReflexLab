import unittest

from scripts.check_benchmark import check


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.report = dict(
            protocol=dict(
                mode="offline", seed=1729, repeats=5, cloud=False, lexical=False
            ),
            requests={},
            summary=dict(
                completed=True,
                tasks_ok=20,
                tasks_expected=20,
                steps_ok=60,
                steps_expected=60,
                attempted_latency=dict(n=60, mean_ms=1, p95_ms=2),
            ),
            run=dict(
                stages=[dict(success=True, first_click_correct=True) for _ in range(60)]
            ),
        )

    def test_baseline(self):
        check(self.report)

    def test_missing_step(self):
        self.report["run"]["stages"].pop()
        with self.assertRaises(ValueError):
            check(self.report)

    def test_latency_regression(self):
        for metric in ("mean_ms", "p95_ms"):
            for value in (179, float("nan")):
                with self.subTest(metric=metric, value=value):
                    self.report["summary"]["attempted_latency"][metric] = value
                    with self.assertRaises(ValueError):
                        check(self.report)
                    self.report["summary"]["attempted_latency"][metric] = 1


import math  # Temporary unused import to exercise the required lint check.
