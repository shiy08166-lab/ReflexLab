"""Observe ReflexLab CI for a verified PR, without merging."""
import json
import time

from .models import now
from .tree_batch import benchmark

REQUIRED = {"Unit tests (Python 3.11)", "Unit tests (Python 3.13)",
            "Code quality", "Offline benchmark regression"}


def inspect_run(get, number, branch, sha, row):
    runs = get("actions/workflows/ci.yml/runs", event="pull_request",
               head_sha=sha, branch=branch)["workflow_runs"]
    matches = [r for r in runs if r["head_sha"] == sha and r["head_branch"] == branch
               and r["event"] == "pull_request" and r["name"] == "ReflexLab CI"]
    if not matches:
        return "waiting"
    run = max(matches, key=lambda r: (r["id"], r["run_attempt"]))
    row.update(run_id=run["id"], attempt=run["run_attempt"], url=run["html_url"],
               status=run["status"], conclusion=run["conclusion"],
               created_at=run.get("created_at"), updated_at=run.get("updated_at"))
    if run["status"] != "completed":
        return "waiting"
    jobs = get(f"actions/runs/{run['id']}/attempts/{run['run_attempt']}/jobs",
               per_page=100)["jobs"]
    row["jobs"] = {j["name"]: j["conclusion"] for j in jobs}
    if run["conclusion"] != "success" or not REQUIRED.issubset(row["jobs"]):
        return "failed"
    if any(j["conclusion"] != "success" for j in jobs):
        return "failed"
    pr = get(f"pulls/{number}")
    if (pr["head"]["sha"] != sha or pr["base"]["ref"] != "main"
            or pr["state"] != "open" or pr["merged"]):
        return "changed"
    return "passed"


def watch(repo, result, report, timeout=600, *, token=None):
    """Poll public metadata only. Resume from an existing publication report."""
    import httpx

    start = now()
    pr = result["steps"][-1]["evidence"]
    branch = result["steps"][0]["evidence"]["branch"]
    ci = result["ci"] = dict(polls=[], status="waiting")
    result["end_to_end_ok"] = False

    def save():
        ci["wait_ms"] = now() - start
        result["end_to_end_ms"] = result["total_ms"] + ci["wait_ms"]
        tmp = report.with_suffix(".partial")
        tmp.write_text(json.dumps(result, indent=2))
        tmp.replace(report)

    headers = {"Cache-Control": "no-cache"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with httpx.Client(base_url=f"https://api.github.com/repos/{repo}/",
                      timeout=15, headers=headers) as client:
        def get(path, **params):
            response = client.get(path, params=params)
            response.raise_for_status()
            return response.json()

        while now() - start < timeout * 1000:
            row = dict(at_ms=now()-start)
            ci["polls"].append(row)
            try:
                state = inspect_run(get, pr["number"], branch, pr["head_sha"], row)
            except httpx.HTTPStatusError as exc:
                row["http_error"] = exc.response.status_code
                state = "waiting" if row["http_error"] >= 500 else "unavailable"
            except httpx.RequestError as exc:
                row["error"] = type(exc).__name__
                state = "waiting"
            ci["status"] = state
            if state != "waiting":
                break
            save()
            time.sleep(5)
        else:
            ci["status"] = "timeout"
    result["end_to_end_ok"] = ci["status"] == "passed"
    result["status"] = "awaiting_human_review" if result["end_to_end_ok"] else "ci_stopped"
    save()
    return result


def publish_and_wait(root, request, files, identity, report, token):
    result = benchmark(root, request, files, identity, report, token)
    if result["workflow_ok"]:
        return watch(request.repo, result, report, token=token)
    return result
