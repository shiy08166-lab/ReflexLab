import unittest

from reflexlab.agent import Request
from reflexlab.graphql_publish import build_input, checked_oid
from reflexlab.models import Stopped


class GraphQLTests(unittest.TestCase):
    def test_expected_head(self):
        req = Request("example/demo", "main", "feature/test", "Test", "Body")
        data = build_input(req, "base", {"docs/example.md": b"abc"})
        self.assertEqual(data["expectedHeadOid"], "base")
        self.assertEqual(data["fileChanges"]["additions"][0]["contents"], "YWJj")

    def test_account_attribution_can_change_commit_id(self):
        commit = dict(oid="remote", tree=dict(oid="tree"),
                      parents=dict(nodes=[dict(oid="base")]))
        data = dict(data=dict(createCommitOnBranch=dict(commit=commit)))
        self.assertEqual(checked_oid(data, "tree", "base"), "remote")
        with self.assertRaises(Stopped):
            checked_oid(data, "other", "base")
        with self.assertRaises(Stopped):
            checked_oid(data, "tree", "other")

    def test_partial_error(self):
        with self.assertRaises(Stopped):
            checked_oid({"errors": [{}]}, "tree", "base")
