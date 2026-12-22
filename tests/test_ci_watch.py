import unittest
from reflexlab.ci_watch import REQUIRED, inspect_run


class WatchTests(unittest.TestCase):
    def check(self, sha="abc", jobs=REQUIRED, head="abc", conclusion="success"):
        def get(path, **params):
            if path.endswith("/runs"):
                return dict(workflow_runs=[dict(
                    id=1, run_attempt=1, head_sha=sha, head_branch="feature/demo",
                    name="ReflexLab CI", event="pull_request", html_url="example",
                    status="completed", conclusion="success")])
            if path.endswith("/jobs"):
                return dict(jobs=[dict(name=n, conclusion=conclusion) for n in jobs])
            return dict(head=dict(sha=head), base=dict(ref="main"), state="open", merged=False)

        return inspect_run(get, 1, "feature/demo", "abc", {})

    def test_success(self):
        self.assertEqual(self.check(), "passed")

    def test_wrong_commit(self):
        self.assertEqual(self.check(sha="other"), "waiting")

    def test_missing_or_failed(self):
        self.assertEqual(self.check(jobs=set()), "failed")
        self.assertEqual(self.check(conclusion="failure"), "failed")

    def test_updated_pr(self):
        self.assertEqual(self.check(head="changed"), "changed")
