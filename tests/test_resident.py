import unittest
from reflexlab.agent import Request
from reflexlab.models import Stopped
from reflexlab.resident import NativeActions


class NativeTests(unittest.TestCase):
    def setUp(self):
        req = Request("example/demo", "main", "feature/demo", "Test", "Body")
        self.agent = NativeActions(None, req, {}, "", None)
        self.agent.checking = True
        self.agent.refs = None

    def test_one_snapshot_then_live_verification(self):
        a = self.agent
        a.request = lambda *args, **kwargs: []
        a.git = lambda *args: "aaa refs/heads/main"
        self.assertEqual(a.remote("main"), "aaa")
        a.git = lambda *args: "bbb refs/heads/feature/demo"
        self.assertEqual(a.remote("feature/demo"), "")
        a.checking = False
        self.assertEqual(a.remote("feature/demo"), "bbb")

    def test_existing_pr_stops_job(self):
        a = self.agent
        a.request = lambda *args, **kwargs: [{"number": 1}]
        a.git = lambda *args: "aaa refs/heads/main"
        with self.assertRaises(Stopped):
            a.remote("main")
