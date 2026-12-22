import tempfile
import unittest
from pathlib import Path

from reflexlab.agent import STEPS, Request, check_pr, run_agent, safe_files

from reflexlab.models import Stopped


class Recorder:
    def __init__(self, fail=None):
        self.events = []
        self.fail = fail

    def preflight(self):
        pass

    def __getattr__(self, name):
        def action(e):
            self.events.append(name)
            if self.fail == name:
                raise RuntimeError()

        return action


class AgentTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "report.json"

    def test_stops_for_review(self):
        a = Recorder()
        r = run_agent(a, self.path)
        self.assertEqual(tuple(a.events), STEPS)
        self.assertEqual(r["status"], "awaiting_human_review")
        self.assertEqual(r["latency"]["n"], 4)

    def test_fail_closed(self):
        a = Recorder("push")
        r = run_agent(a, self.path)
        self.assertFalse(r["workflow_ok"])
        self.assertEqual(a.events, ["branch", "commit", "push"])
        self.assertEqual(r["latency"]["n"], 3)

    def test_untrusted_plan(self):
        class Other:
            def plan(self, goal):
                return STEPS + ("merge",)

        a = Recorder()
        self.assertFalse(run_agent(a, self.path, Other())["workflow_ok"])
        self.assertFalse(a.events)

    def test_paths(self):
        for name in ["../x.py", ".env", "results.json", "foo/.git/config", "x.py"]:
            with self.assertRaises(Stopped):
                safe_files(self.root, [name])
        (self.root / "readme.md").write_text("hello")
        self.assertEqual(safe_files(self.root, ["readme.md"]), {"readme.md": b"hello"})

    def test_verify_head(self):
        req = Request("example/demo", "main", "feature/test", "Test", "Demo")
        pr = dict(
            url="https://github.com/example/demo/pull/1",
            state="open",
            number=1,
            base="main",
            head=req.head,
            base_sha="a",
            head_sha="b",
            merged=False,
        )
        self.assertEqual(check_pr(pr, req, "b", "a"), 1)
        with self.assertRaises(Stopped):
            check_pr(pr, req, "other", "a")
