"""Session-scoped PR worker. One job at a time, no merge action."""
from concurrent.futures import ThreadPoolExecutor
import json

from .agent import PullRequestActions, require, run_agent
from .agent_timing import phases
from .direct_pr import DirectActions
from .models import now


class NativeActions(DirectActions):
    def preflight(self):
        self.desktop = False
        self.completed = []
        self.refs = None
        self.checking = True
        try:
            PullRequestActions.preflight(self)
        finally:
            self.checking = False
        self.ready = now()

    def remote(self, branch):
        if not self.checking:
            return super().remote(branch)
        if self.refs is None:
            # Parent checks the local root and origin before calling remote.
            start = now()
            req = self.req
            names = ["refs/heads/" + b for b in (req.base, req.head)]
            with ThreadPoolExecutor(max_workers=1) as pool:
                query = pool.submit(self.request, "GET", params={
                    "head": req.repo.split("/")[0] + ":" + req.head, "state": "open"
                })
                raw = self.git("ls-remote", "origin", *names)
                self.refs_ms = now() - start
                require(query.result() == [], "PR already open")
            self.parallel_ms = now() - start
            self.refs = {ref: sha for sha, ref in
                         (line.split() for line in raw.splitlines())}
        return self.refs.get("refs/heads/" + branch, "")

    def push(self, e):
        e.update(app="git", method="native push")
        super().push(e)


class Resident:
    """Keep a single worker and HTTP connection pool alive across reviewed jobs."""
    def __init__(self, token):
        import httpx

        self.client = httpx.Client(
            headers={"Authorization": "Bearer " + token,
                     "Accept": "application/vnd.github+json"},
            timeout=45, limits=httpx.Limits(max_connections=1, keepalive_expiry=90))
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.worker.submit(now).result()

    def close(self):
        self.worker.shutdown(wait=True)
        self.client.close()

    def submit(self, root, request, files, identity, report, adapter=NativeActions):
        return self.worker.submit(self._run, now(), root, request, dict(files),
                                  identity, report, adapter)

    def _run(self, start, root, request, files, identity, report, adapter):
        require(not report.exists() and not report.is_symlink()
                and not report.resolve().is_relative_to(root.resolve()),
                "Use a new report outside the checkout")
        report.parent.mkdir(parents=True, exist_ok=True)
        actions = adapter(root, request, files, identity, self.client)
        result = run_agent(actions, report)
        end = now()
        for row in result["steps"]:
            if row["step"] == "pull_request" and row["ok"]:
                row["evidence"]["transport"] = "direct_rest"
        result.update(
            http=actions.calls, phases=phases(result["steps"]),
            created_number=getattr(actions, "created_number", None),
            agent_model_calls=0, agent_model_tokens=0, resident_job_ms=end-start,
            workflow_ms=end-actions.ready if hasattr(actions, "ready") else None,
            parallel_ms=getattr(actions, "parallel_ms", None),
            refs_ms=getattr(actions, "refs_ms", None),
            timing_notes="Push response includes Git exit. Remote push time is subsequent SHA verification. PR time includes readback.")
        report.write_text(json.dumps(result, indent=2))
        return result
