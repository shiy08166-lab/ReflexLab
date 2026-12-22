"""Direct GitHub PR creation with one pooled client and verified readback."""
from concurrent.futures import ThreadPoolExecutor
import json

from .agent import check_pr, require, run_agent
from .agent_timing import TimedActions, phases
from .models import now


def normalize(data):
    return dict(number=data["number"], url=data["html_url"], state=data["state"],
                merged=data["merged"], base=data["base"]["ref"],
                head=data["head"]["ref"], base_sha=data["base"]["sha"],
                head_sha=data["head"]["sha"])


class DirectActions(TimedActions):
    def __init__(self, root, request, files, identity, client):
        super().__init__(root, request, files, identity, self.direct, True)
        self.client = client
        self.calls = []
        self.streams = []

    def request(self, method, suffix="", **kwargs):
        start = now()
        row = dict(method=method, path=suffix or "/pulls")
        self.calls.append(row)
        try:
            response = self.client.request(
                method, f"https://api.github.com/repos/{self.req.repo}/pulls{suffix}",
                follow_redirects=False, **kwargs
            )
            stream = response.extensions.get("network_stream")
            row.update(status=response.status_code, protocol=response.http_version,
                       reused=any(s is stream for s in self.streams) if stream else None)
            self.streams.append(stream)
            response.raise_for_status()
            return response.json()
        finally:
            row["elapsed_ms"] = now() - start

    def preflight(self):
        super().preflight()
        existing = self.request("GET", params={
            "head": self.req.repo.split("/")[0] + ":" + self.req.head,
            "state": "open",
        })
        require(existing == [], "PR already open")
        self.ready = now()

    def direct(self, req):
        data = self.request("POST", json=dict(title=req.title, body=req.body,
                                              head=req.head, base=req.base))
        create = self.calls[-1]["elapsed_ms"]
        number = data["number"]
        require(type(number) is int and number > 0, "Invalid PR number")
        self.created_number = number
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.request, "GET", f"/{number}")
            check_pr(normalize(data), req, self.revision, self.base)
            result = normalize(pending.result())
        require(result["number"] == number, "Readback mismatch")
        result.update(create_call_ms=create, read_call_ms=self.calls[-1]["elapsed_ms"])
        return result


def benchmark(root, request, files, identity, report, token):
    import httpx

    require(not report.exists() and not report.resolve().is_relative_to(root.resolve()),
            "Choose a fresh report outside the checkout")
    report.parent.mkdir(parents=True, exist_ok=True)
    start = now()
    with httpx.Client(headers={"Authorization": "Bearer " + token,
                               "Accept": "application/vnd.github+json"},
                      timeout=45, limits=httpx.Limits(max_connections=1,
                                                     keepalive_expiry=90)) as client:
        actions = DirectActions(root, request, files, identity, client)
        result = run_agent(actions, report)
        end = now()
        for row in result["steps"]:
            if row["step"] == "pull_request" and row["ok"]:
                row["evidence"]["transport"] = "direct_rest"
        result.update(http=actions.calls, total_ms=end-start,
                      workflow_ms=end-actions.ready if hasattr(actions, "ready") else None,
                      created_number=getattr(actions, "created_number", None),
                      phases=phases(result["steps"]), agent_model_calls=0,
                      agent_model_tokens=0, verification="background GET joined before success")
        tmp = report.with_suffix(".partial")
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False))
        tmp.replace(report)
        return result
