import unittest
from reflexlab.agent import Request
from reflexlab.git_database import DatabaseActions
from reflexlab.models import Stopped


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        req = Request("example/demo", "main", "feature/test", "Title", "Body")
        self.a = DatabaseActions(None, req, {}, "", None)
        self.a.revision = "new"
        self.ref = dict(ref="refs/heads/feature/test", object=dict(sha="new"))

    def test_non_force_and_readback(self):
        calls = []

        def fake(method, path, **kwargs):
            calls.append((method, path, kwargs))
            return self.ref

        self.a.db = fake
        self.a.advance({})
        self.assertFalse(calls[0][2]["json"]["force"])
        self.assertEqual(calls[1][:2], ("GET", "ref/heads/feature/test"))

    def test_changed_remote(self):
        self.a.db = lambda method, path, **kw: (
            self.ref if method == "PATCH" else dict(self.ref, object=dict(sha="other")))
        with self.assertRaises(Stopped):
            self.a.advance({})

    def test_wrong_branch(self):
        with self.assertRaises(Stopped):
            self.a.verify_ref(dict(self.ref, ref="refs/heads/main"), "new")
