"""Publish reviewed additions through GitHub's Git Database endpoints."""
import json
from .agent import require
from .models import now
from .resident import NativeActions, Resident


class DatabaseActions(NativeActions):
    def db(self, method, path, **kwargs):
        row = dict(method=method, path="/git/" + path)
        self.calls.append(row)
        start = now()
        try:
            url = f"https://api.github.com/repos/{self.req.repo}/git/{path}"
            response = self.client.request(method, url, follow_redirects=False, **kwargs)
            stream = response.extensions.get("network_stream")
            row.update(status=response.status_code, protocol=response.http_version,
                       reused=any(s is stream for s in self.streams) if stream else None)
            self.streams.append(stream)
            response.raise_for_status()
            return response.json()
        finally:
            row["elapsed_ms"] = now() - start

    def verify_ref(self, data, expected):
        require(data["ref"] == "refs/heads/" + self.req.head
                and data["object"]["sha"] == expected, "Unexpected Git ref")

    def branch(self, e):
        self.measure("branch", self.create_branch, e)

    def create_branch(self, e):
        ref = "refs/heads/" + self.req.head
        data = self.db("POST", "refs", json={"ref": ref, "sha": self.base})
        self.verify_ref(data, self.base)
        e.update(branch=self.req.head, base=self.base)

    def commit(self, e):
        self.measure("commit", self.create_commit, e)

    def create_commit(self, e):
        entries = [dict(path=name, mode="100644", type="blob", content=raw.decode())
                   for name, raw in sorted(self.files.items())]
        base_tree = self.git("rev-parse", self.base + "^{tree}")
        tree = self.db("POST", "trees", json=dict(base_tree=base_tree, tree=entries))
        identity = dict(name="ReflexLab contributors", email=self.identity)
        data = self.db("POST", "commits", json=dict(
            message=self.req.title, tree=tree["sha"], parents=[self.base],
            author=identity, committer=identity))
        require(data["tree"]["sha"] == tree["sha"]
                and [p["sha"] for p in data["parents"]] == [self.base]
                and all(data[k]["email"] == self.identity for k in ("author", "committer")),
                "Unexpected commit")
        self.revision = data["sha"]
        e.update(sha=self.revision, tree=tree["sha"], files=sorted(self.files))

    def push(self, e):
        self.measure("push", self.advance, e)

    def advance(self, e):
        name = "heads/" + self.req.head
        data = self.db("PATCH", "refs/" + name, json=dict(sha=self.revision, force=False))
        self.verify_ref(data, self.revision)
        start = now()
        self.verify_ref(self.db("GET", "ref/" + name), self.revision)
        e.update(verified_sha=self.revision, remote_verify_ms=now() - start)


def benchmark(root, request, files, identity, report, token):
    start = now()
    worker = Resident(token)
    try:
        result = worker.submit(root, request, files, identity, report,
                               adapter=DatabaseActions).result()
    finally:
        worker.close()
    result.update(total_ms=now() - start, first_pass=result["workflow_ok"],
                  timing_notes="Response includes branch creation, tree plus commit, "
                  "ref update or PR creation respectively. Push verification is a "
                  "separate GET. PR duration includes readback. Total includes "
                  "setup, parallel preflight, all actions and worker shutdown.")
    report.write_text(json.dumps(result, indent=2))
    return result
