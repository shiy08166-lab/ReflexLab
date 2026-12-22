import unittest

from reflexlab.ci_summary import aggregate


class SummaryTests(unittest.TestCase):
    def test_publication_is_not_ci_success(self):
        done = dict(steps=[], workflow_ok=True, total_ms=10, end_to_end_ok=True,
                    ci=dict(wait_ms=20), end_to_end_ms=30)
        failed = dict(done, end_to_end_ok=False)
        stopped = dict(steps=[], workflow_ok=False, total_ms=3)
        stats = aggregate([done, failed, stopped])
        self.assertEqual(stats["success_rate"], 1 / 3)
        self.assertEqual(stats["publications"], 2)
        self.assertEqual(stats["ci_wait_ms"]["n"], 2)
        self.assertEqual(stats["end_to_end_ms"]["mean_ms"], 21)
