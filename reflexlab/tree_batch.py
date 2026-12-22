"""Overlap local commit with one remote tree write."""
from concurrent.futures import ThreadPoolExecutor
import json

from .agent import PullRequestActions, require
from .hybrid import Hybrid
from .models import now
from .resident import Resident


class Batch(Hybrid):
    def write_tree(self, base):
        entries = [dict(path=k, mode="100644", type="blob", content=v.decode())
                   for k, v in sorted(self.files.items())]
        start = now()
        tree = self.db("POST", "trees", json=dict(base_tree=base, tree=entries))
        return tree["sha"], start, now()

    def commit(self, e):
        self.measure("commit", self.overlap, e)

    def overlap(self, e):
        base = self.git("rev-parse", self.base + "^{tree}")
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = self.pool.submit(self.write_tree, base)
        self.local_start = now()
        try:
            PullRequestActions.commit(self, e)
        finally:
            self.local_end = now()
            self.pool.shutdown(wait=not hasattr(self, "revision"))

    def advance(self, e):
        start = now()
        tree, t0, t1 = self.pending.result()
        e.update(tree_ms=t1-t0, tree_wait_ms=now()-start,
                 overlap_ms=max(0, min(t1, self.local_end)-max(t0, self.local_start)))
        require(self.git("rev-parse", "HEAD") == self.revision
                and self.git("branch", "--show-current") == self.req.head
                and self.git("rev-parse", "HEAD^{tree}") == tree, "Local mismatch")
        dates = self.git("log", "-1", "--format=%aI%n%cI").splitlines()
        people = [dict(name="ReflexLab contributors", email=self.identity, date=d)
                  for d in dates]
        data = self.db("POST", "commits", json=dict(
            tree=tree, message=self.req.title + "\n", parents=[self.base],
            author=people[0], committer=people[1]))
        require(data["sha"] == self.revision, "Commit mismatch")
        ref = "heads/" + self.req.head
        created = self.db("POST", "refs", json=dict(ref="refs/" + ref, sha=self.revision))
        self.verify_ref(created, self.revision)
        verify = now()
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.db, "GET", "ref/" + ref)
            require(self.git("rev-parse", "HEAD") == self.revision, "Head moved")
            self.verify_ref(pending.result(), self.revision)
        e.update(verified_sha=self.revision, remote_verify_ms=now()-verify)


def benchmark(root, request, files, identity, report, token):
    start = now()
    worker = Resident(token)
    try:
        result = worker.submit(root, request, files, identity, report,
                               adapter=Batch).result()
    finally:
        worker.close()
    result.update(total_ms=now()-start, first_pass=result["workflow_ok"],
                  timing_notes="Commit includes tree dispatch. Publish includes residual "
                  "tree wait and writes through ref creation. Total includes preflight, "
                  "setup, verification and shutdown.")
    report.write_text(json.dumps(result, indent=2))
    return result
