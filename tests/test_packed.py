import unittest
from unittest.mock import Mock

from reflexlab.agent import Request
from reflexlab.models import Stopped
from reflexlab.packed import Packed


class PackedTests(unittest.TestCase):
    def setUp(self):
        req = Request("example/demo", "main", "feature/test", "Test", "Body")
        self.agent = Packed(None, req, {}, "", None)
        self.agent.revision = "abc"
        self.agent.git = Mock(side_effect=["feature/test", "abc", "", "abc"])
        self.agent.read_head = Mock(return_value={
            "ref": "refs/heads/feature/test", "object": {"sha": "abc"}})

    def test_single_push(self):
        evidence = {}
        self.agent.publish(evidence)
        self.assertEqual(evidence["verified_sha"], "abc")
        self.agent.git.assert_any_call("push", "--porcelain", "--no-follow-tags",
                                       "origin", "abc:refs/heads/feature/test")
        self.agent.read_head.assert_called_once()

    def test_wrong_sha(self):
        self.agent.read_head.return_value["object"]["sha"] = "different"
        with self.assertRaises(Stopped):
            self.agent.publish({})

    def test_wrong_branch(self):
        self.agent.git.side_effect = ["main"]
        with self.assertRaises(Stopped):
            self.agent.publish({})
        self.agent.read_head.assert_not_called()
