"""One authenticated connection pool from warm-up through PR verification."""
import json
import time

from .agent import require, run_agent
from .agent_timing import phases
from .ci_watch import inspect_run
from .models import now
from .tree_batch import Batch


def observe(client, req, result, save, timeout=600):
    import httpx

    start = now()
    ci = result["ci"] = dict(polls=[], status="waiting")
    pr = result["steps"][-1]["evidence"]

    def get(path, **params):
        response = client.get(f"https://api.github.com/repos/{req.repo}/{path}",
                              params=params, headers={"Cache-Control": "no-cache"}, timeout=15)
        response.raise_for_status()
        return response.json()

    while now() - start < timeout * 1000:
        row = dict(at_ms=now()-start)
        ci["polls"].append(row)
        try:
            ci["status"] = inspect_run(get, pr["number"], req.head, pr["head_sha"], row)
        except httpx.HTTPStatusError as exc:
            row["http_error"] = exc.response.status_code
            ci["status"] = "waiting" if row["http_error"] >= 500 else "unavailable"
        except httpx.RequestError as exc:
            row["error"] = type(exc).__name__
        if ci["status"] != "waiting":
            break
        save()
        time.sleep(5)
    else:
        ci["status"] = "timeout"
    ci["wait_ms"] = now()-start
    result["end_to_end_ok"] = ci["status"] == "passed"
    result["status"] = "awaiting_human_review" if result["end_to_end_ok"] else "ci_stopped"


def publish_and_wait(root, request, files, identity, report, token, *, proxy=None, hook=None):
    import httpx

    require(not report.exists() and not report.is_symlink()
            and not report.resolve().is_relative_to(root.resolve()), "Unsafe report")
    report.parent.mkdir(parents=True, exist_ok=True)
    start = now()
    scope = "warmup"

    def on_request(req):
        if hook:
            hook(req, scope)

    def save():
        tmp = report.with_suffix(".partial")
        tmp.write_text(json.dumps(result, indent=2))
        tmp.replace(report)

    with httpx.Client(proxy=proxy, trust_env=False, timeout=45, follow_redirects=False,
                      headers={"Authorization": "Bearer " + token,
                               "Accept": "application/vnd.github+json"},
                      limits=httpx.Limits(max_connections=1, max_keepalive_connections=1,
                                          keepalive_expiry=120),
                      event_hooks={"request": [on_request]}) as client:
        warm = now()
        client.get("https://api.github.com/rate_limit").raise_for_status()
        warm_ms = now()-warm
        scope = "publication"
        actions = Batch(root, request, files, identity, client)
        result = run_agent(actions, report)
        end = now()
        if result["workflow_ok"]:
            result["steps"][-1]["evidence"]["transport"] = "direct_rest"
        result.update(total_ms=end-start, warmup_ms=warm_ms, http=actions.calls,
                      workflow_ms=end-actions.ready if hasattr(actions, "ready") else None,
                      refs_ms=getattr(actions, "refs_ms", None),
                      phases=phases(result["steps"]), first_pass=result["workflow_ok"],
                      created_number=getattr(actions, "created_number", None),
                      agent_model_calls=0, agent_model_tokens=0, end_to_end_ok=False)
        save()
        if result["workflow_ok"]:
            scope = "ci"
            observe(client, request, result, save)
    result["end_to_end_ms"] = now()-start
    save()
    return result
