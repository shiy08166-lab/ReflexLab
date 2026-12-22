"""Publish one Git pack, then verify the ref via the warm REST client."""
import json
from concurrent.futures import ThreadPoolExecutor

from .agent import require
from .ci_watch import watch
from .models import now
from .resident import NativeActions, Resident


class Packed(NativeActions):
    def read_head(self):
        path = f"/git/ref/heads/{self.req.head}"
        start = now()
        row = dict(method="GET", path=path)
        self.calls.append(row)
        try:
            response = self.client.get(
                f"https://api.github.com/repos/{self.req.repo}{path}",
                follow_redirects=False,
            )
            stream = response.extensions.get("network_stream")
            row.update(status=response.status_code,
                       reused=any(s is stream for s in self.streams) if stream else None)
            response.raise_for_status()
            return response.json()
        finally:
            row["elapsed_ms"] = now() - start

    def push(self, e):
        self.measure("push", self.publish, e)

    def publish(self, e):
        ref = "refs/heads/" + self.req.head
        require(self.git("branch", "--show-current") == self.req.head
                and self.git("rev-parse", "HEAD") == self.revision, "Head changed")
        start = now()
        self.git("push", "--porcelain", "--no-follow-tags", "origin",
                 self.revision + ":" + ref)
        verify = now()
        e.update(method="git push", git_ms=verify-start)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.read_head)
            require(self.git("rev-parse", "HEAD") == self.revision, "Head moved")
            data = pending.result()
        require(data["ref"] == ref and data["object"]["sha"] == self.revision,
                "Remote ref mismatch")
        e.update(verified_sha=self.revision, remote_verify_ms=now()-verify)


def publish_and_wait(root, request, files, identity, report, token, adapter=Packed):
    start = now()
    worker = Resident(token)
    try:
        result = worker.submit(root, request, files, identity, report,
                               adapter=adapter).result()
    finally:
        worker.close()
    result.update(total_ms=now()-start, first_pass=result["workflow_ok"],
                  timing_notes="Push includes Git exit. REST ref verification follows. "
                  "Publication includes setup and preflight. CI wait is separate.")
    report.write_text(json.dumps(result, indent=2))
    if result["workflow_ok"]:
        return watch(request.repo, result, report, token=token)
    return result
