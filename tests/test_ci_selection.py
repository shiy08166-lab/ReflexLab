import unittest

from reflexlab.ci_watch import inspect_run


class RunSelectionTests(unittest.TestCase):
    def setUp(self):
        self.run = dict(id=7, run_attempt=1, head_sha="abc", head_branch="feature/x",
                        event="pull_request", name="ReflexLab CI", html_url="example",
                        status="completed", conclusion="success")

    def pending(self, runs):
        def get(path, **params):
            self.assertTrue(path.endswith("/runs"))
            return {"workflow_runs": runs}

        row = {}
        self.assertEqual(inspect_run(get, 1, "feature/x", "abc", row), "waiting")
        return row

    def test_ignore_unrelated_runs(self):
        self.assertEqual(self.pending([dict(self.run, event="push"),
                                       dict(self.run, head_branch="feature/y"),
                                       dict(self.run, name="Other")]), {})

    def test_latest_attempt_wins(self):
        current = dict(self.run, run_attempt=2, status="queued", conclusion=None)
        self.assertEqual(self.pending([current, self.run])["attempt"], 2)
