import unittest

from reflexlab.agent_timing import TimedActions, phases
from reflexlab.models import Stopped


class PhaseTests(unittest.TestCase):
    def test_missing_remote_is_not_zero(self):
        data = phases([{"evidence": {"response_ms": 3}},
                       {"evidence": {"response_ms": 4, "remote_ms": 12}}])
        self.assertEqual(data["remote_ms"]["n"], 1)
        self.assertEqual(data["response_ms"]["p95_ms"], 4)

    def test_order_before_action(self):
        agent = TimedActions(None, None, {}, "", None, True)
        agent.completed = []
        with self.assertRaises(Stopped):
            agent.measure("push", lambda _: self.fail(), {})
