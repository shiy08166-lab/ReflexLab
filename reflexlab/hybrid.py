"""Local Git with parallel object uploads and verified GitHub publication."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess

from .agent import require, run_agent
from .agent_timing import TimedActions, phases
from .git_database import DatabaseActions
from .models import now


class Hybrid(DatabaseActions):
    branch = TimedActions.branch
    commit = TimedActions.commit

    def git(self, *args):
        if "commit" not in args:
            return super().git(*args)
        env = dict(os.environ, TZ="UTC", GIT_TERMINAL_PROMPT="0")
        for key in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
            env.pop(key, None)
        return subprocess.run(["git", *args], cwd=self.root, env=env, check=True,
                              capture_output=True, text=True, timeout=60).stdout.strip()

    def upload(self, item):
        path, raw = item
        blob = self.db("POST", "blobs", json=dict(content=raw.decode(), encoding="utf-8"))
        return dict(path=path, type="blob", mode="100644", sha=blob["sha"])

    def advance(self, e):
        require(self.git("rev-parse", "HEAD") == self.revision
                and self.git("branch", "--show-current") == self.req.head,
                "Local head changed")
        tree = self.git("rev-parse", "HEAD^{tree}")
        base = self.git("rev-parse", self.base + "^{tree}")
        dates = self.git("log", "-1", "--format=%aI%n%cI").splitlines()
        people = [dict(name="ReflexLab contributors", email=self.identity, date=d)
                  for d in dates]
        with ThreadPoolExecutor(max_workers=3) as pool:
            start = now()
            entries = list(pool.map(self.upload, sorted(self.files.items())))
            e["blob_batch_ms"] = now() - start
            remote = self.db("POST", "trees", json=dict(base_tree=base, tree=entries))
            require(remote["sha"] == tree, "Tree mismatch")
            data = self.db("POST", "commits", json=dict(
                tree=tree, message=self.req.title + "\n", parents=[self.base],
                author=people[0], committer=people[1]))
            e.update(local_sha=self.revision, remote_sha=data["sha"])
            require(data["sha"] == self.revision, "Commit mismatch")
            ref = "heads/" + self.req.head
            created = self.db("POST", "refs", json=dict(
                ref="refs/" + ref, sha=self.revision))
            self.verify_ref(created, self.revision)
            verify = now()
            pending = pool.submit(self.db, "GET", "ref/" + ref)
            require(self.git("rev-parse", "HEAD") == self.revision, "Head moved")
            self.verify_ref(pending.result(), self.revision)
            e.update(verified_sha=self.revision, remote_verify_ms=now() - verify)


def benchmark(root, request, files, identity, report, token):
    import httpx

    start = now()
    require(not report.exists() and not report.is_symlink()
            and not report.resolve().is_relative_to(root.resolve()), "Unsafe report")
    report.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"Authorization": "Bearer " + token}, timeout=45,
                      limits=httpx.Limits(max_connections=3, keepalive_expiry=90)) as client:
        actions = Hybrid(root, request, files, identity, client)
        result = run_agent(actions, report)
        end = now()
    for row in result["steps"]:
        if row["step"] == "pull_request" and row["ok"]:
            row["evidence"]["transport"] = "direct_rest"
    result.update(total_ms=now()-start, first_pass=result["workflow_ok"],
                  workflow_ms=end-actions.ready if hasattr(actions, "ready") else None,
                  http=actions.calls, phases=phases(result["steps"]),
                  created_number=getattr(actions, "created_number", None),
                  agent_model_calls=0, agent_model_tokens=0,
                  timing_notes="Total includes setup and preflight. Publish response "
                  "includes all object writes and ref creation. Readback is joined.")
    report.write_text(json.dumps(result, indent=2))
    return result
