import unittest

from reflexlab.agent import Request
from reflexlab.direct_pr import DirectActions
from reflexlab.models import Stopped


class DirectTests(unittest.TestCase):
    def run_case(self, sha):
        req = Request("example/demo", "main", "feature/test", "Test", "Test")
        agent = DirectActions(None, req, {}, "", None)
        agent.base, agent.revision = "a", "b"

        def fake(method, *args, **kwargs):
            agent.calls.append(dict(elapsed_ms=1))
            return dict(number=1, html_url="https://github.com/example/demo/pull/1",
                        state="open", merged=False, base=dict(ref="main", sha="a"),
                        head=dict(ref="feature/test", sha="b" if method == "POST" else sha))

        agent.request = fake
        agent.completed = ["branch", "commit", "push"]
        evidence = {}
        agent.pull_request(evidence)
        return evidence

    def test_verified(self):
        self.assertEqual(self.run_case("b")["number"], 1)

    def test_reject_changed_head(self):
        with self.assertRaises(Stopped):
            self.run_case("c")
