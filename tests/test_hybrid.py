import unittest
from reflexlab.agent import Request
from reflexlab.hybrid import Hybrid
from reflexlab.models import Stopped


class HybridTests(unittest.TestCase):
    def publish(self, commit="new", read="new"):
        req = Request("example/demo", "main", "feature/example", "Test", "Body")
        a = Hybrid(None, req, {"docs/test.md": b"test"}, "", None)
        a.base, a.revision = "base", "new"
        self.paths = []

        def git(*args):
            return {"branch": req.head, "log": "a\nb"}.get(
                args[0], "new" if args[-1] == "HEAD" else "tree")

        def db(method, path, **kwargs):
            self.paths.append(path)
            if path in ("trees", "blobs", "commits"):
                return {"sha": commit if path == "commits" else "tree"}
            return dict(ref="refs/heads/" + req.head,
                        object=dict(sha=read if method == "GET" else "new"))

        a.git, a.db = git, db
        e = {}
        a.advance(e)
        return e

    def test_verified(self):
        self.assertEqual(self.publish()["verified_sha"], "new")

    def test_no_publication_on_mismatch(self):
        with self.assertRaises(Stopped):
            self.publish(commit="other")
        self.assertNotIn("refs", self.paths)

    def test_readback_required(self):
        with self.assertRaises(Stopped):
            self.publish(read="other")
