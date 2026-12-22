import unittest
from concurrent.futures import Future
from reflexlab.tree_batch import Batch
from reflexlab.models import Stopped


class BatchTests(unittest.TestCase):
    def test_inline(self):
        a = Batch(None, None, {k: b"sample" for k in "abc"}, "", None)
        calls = []

        def db(method, path, **kw):
            calls.append((method, path, kw["json"]))
            return {"sha": "tree"}

        a.db = db
        self.assertEqual(a.write_tree("base")[0], "tree")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][:2], ("POST", "trees"))
        self.assertEqual([x["content"] for x in calls[0][2]["tree"]], ["sample"] * 3)

    def test_failed_tree_stops_publish(self):
        a = Batch(None, None, {}, "", None)
        a.pending = Future()
        a.pending.set_exception(Stopped("Tree failed"))
        with self.assertRaises(Stopped):
            a.advance({})
