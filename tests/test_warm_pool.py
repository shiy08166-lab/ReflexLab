import unittest
from unittest.mock import Mock, patch

from reflexlab.warm_pool import observe


class PoolTests(unittest.TestCase):
    @patch.dict("sys.modules", {"httpx": Mock()})
    def test_timeout_is_not_success(self):
        data = dict(steps=[dict(evidence={})])
        observe(None, None, data, lambda: None, timeout=0)
        self.assertFalse(data["end_to_end_ok"])
        self.assertEqual(data["ci"]["status"], "timeout")

    @patch.dict("sys.modules", {"httpx": Mock()})
    @patch("reflexlab.warm_pool.inspect_run", return_value="passed")
    def test_matches_published_head(self, inspect):
        data = dict(steps=[dict(evidence=dict(number=1, head_sha="expected"))])
        observe(None, Mock(head="feature/test"), data, lambda: None)
        self.assertEqual(inspect.call_args.args[1:4], (1, "feature/test", "expected"))
        self.assertTrue(data["end_to_end_ok"])
