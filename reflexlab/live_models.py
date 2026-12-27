"""A one-task model grant owned by the local UI. No credentials in shared state."""

from __future__ import annotations

import json
import re
import secrets
import threading
import time

from .models import Candidate, Stopped, now
from .shopping import FILTERS, clean, need

READY = "models-ready.json"
TTL = 300
MIN_CONFIDENCE = 0.8


def ready(engine):
    """Called under the desktop lock. Only the grant issuer holds the lifetime lock."""
    path = engine.root / READY
    if not path.is_file():
        return None
    grant = json.loads(path.read_text())
    if (
        re.fullmatch("[a-f0-9]{16}", grant["id"])
        and 0 < grant["expires"] - time.monotonic() <= TTL
        and engine.online("models-" + grant["id"])
    ):
        return grant
    return None


def configure(engine, request):
    """Only the private UI pipe can authorize or revoke a future task."""
    from .desktop import LIVE, atomic, host_lock
    from .trial_models import InvalidModel, model_pair

    path = engine.root / READY
    if request["method"] == "revoke_models":
        with engine._lock():
            path.unlink(missing_ok=True)
        return engine.request("status")

    source = request.get("for")
    need(source in ("desktop", "mcp"), "Choose Desktop or MCP.")
    try:
        pair = model_pair(request, consent="one-task")
    except InvalidModel as exc:
        raise Stopped("Check the selected " + str(exc) + " settings.") from None
    ticket = secrets.token_hex(8)
    grant = dict(id=ticket, source=source, expires=time.monotonic() + TTL)
    with engine._lock():
        need(engine._load()["phase"] not in LIVE, "Finish the active task first.")
        need(not ready(engine), "Revoke the previous model grant first.")
        lease = host_lock(engine.root, "models-" + ticket)
        try:
            atomic(path, grant)
            threading.Thread(
                target=_worker, args=(engine, grant, lease, pair), daemon=True
            ).start()
        except Exception:
            lease.close()
            path.unlink(missing_ok=True)
            raise Stopped("Could not start the local model worker.") from None
    return engine.request("status")


def require_grant(engine, source):
    grant = ready(engine)
    need(
        grant and grant["source"] == source,
        "Authorize one model task for this client in Trial setup → Models.",
    )
    return grant


def bind(engine, task, grant, files=None):
    """Atomically consume a grant after local task validation and before dispatch."""
    need(ready(engine) == grant, "Model grant expired. Authorize the task again.")
    (engine.root / READY).unlink()
    task["model_ticket"] = grant["id"]
    task["models"] = dict(
        phase="planning", planner_requests=0, decision_requests=0, decisions=[]
    )
    if files:
        task["model_files"] = list(files)
    offer(task)


def planning_goal(plan):
    """Send a bounded natural-language goal. Never forward an unparsed user prompt."""
    if plan["site"] == "finder":
        goal = (
            "Drag "
            + ", ".join(plan["files"])
            + " in that order from Finder into RL-List in TextEdit. Use one step per file."
        )
    else:
        site = (
            plan.get("name")
            or {"apple-us": "Apple US", "sanmin": "Sanmin"}[plan["site"]]
        )
        goal = f"On {site}, search for {plan['query']}"
        if plan["count"] >= 2:
            goal += f", filter by {plan['category']}"
        if plan["count"] == 3:
            goal += ", and open " + (
                plan.get("title") or "result " + str(plan.get("position", 1))
            )
    return goal + ". Preserve exact labels, file names, ordinals and order."


def operations(plan):
    site = (
        plan.get("name") or {"apple-us": "Apple US", "sanmin": "Sanmin"}[plan["site"]]
    )
    target = plan.get("title") or "result " + str(plan.get("position", 1))
    return [
        f"Search {site} for {plan['query']}",
        f"Filter by {plan['category']}",
        f"Open {target}",
    ][: plan["count"]]


def offer(task, observation=None):
    """Limit each choice to task operations, observed public labels or prepared names."""
    plan = task["plan"]
    index = len(task["steps"])
    if task.get("engine") == "drag":
        labels = [f"Drag {name} to RL-List" for name in task["model_files"]]
        target = task["model_files"].index(plan["files"][index])
    elif observation is not None and index == 1:
        categories = [clean(label) for label in observation["categories"]]
        need(categories.count(plan["category"]) == 1, "Ambiguous or missing filter.")
        categories = [label for label in categories if label in FILTERS]
        labels = ["Filter by " + label for label in categories]
        target = categories.index(plan["category"])
    elif observation is not None and index == 2:
        # Ordinals are enough to choose a result. Keep page text and URLs local.
        labels = [f"Open result {i + 1}" for i in range(len(observation["products"]))]
        target = plan["position"] - 1
    else:
        labels, target = operations(plan), index
    task["model_offer"] = dict(index=index, labels=labels, target=target)
    if index:
        task["models"]["phase"] = "deciding"


def approved(task):
    if "models" not in task:
        return True
    index = len(task["steps"])
    choices = task["models"]["decisions"]
    return len(choices) == index + 1 and choices[index]["accepted"]


def record_step(task, step):
    if "models" in task:
        need(approved(task), "No model decision for this step.")
        step["decision"] = task["models"]["decisions"][-1]


def finish(task):
    if "models" not in task:
        return
    task["models"]["phase"] = task["phase"]
    for key in ("model_ticket", "model_offer", "model_files"):
        task.pop(key, None)


def _client():
    import httpx

    return httpx.Client(timeout=15, follow_redirects=False, trust_env=False)


def _current(engine, ticket):
    task = engine._load()
    if task.get("model_ticket") == ticket:
        return task
    return None


def _worker(engine, grant, lease, pair):
    """Do all network I/O outside the task lock. Late replies cannot restart a task."""
    from .desktop import LIVE

    ticket = grant["id"]
    path = engine.root / READY
    try:
        while True:
            with engine._lock():
                task = _current(engine, ticket)
                if task:
                    break
                if ready(engine) != grant:
                    return
            time.sleep(0.02)
        with _client() as client:
            _run(engine, ticket, pair, client)
    except Exception:
        with engine._lock():
            task = _current(engine, ticket)
            if task and task["phase"] in LIVE:
                stage = (
                    "planning"
                    if not task["models"]["decision_requests"]
                    else "decision"
                )
                engine._end(
                    task, "failed", f"Model {stage} failed. No automatic retry."
                )
    finally:
        with engine._lock():
            if path.exists() and json.loads(path.read_text()).get("id") == ticket:
                path.unlink()
            lease.close()
            (engine.root / ("models-" + ticket + ".lock")).unlink(missing_ok=True)


def _run(engine, ticket, pair, client):
    planner, chooser = pair
    intents = None
    while True:
        with engine._lock():
            task = _current(engine, ticket)
            if not task:
                return
            if task["phase"] == "running" and not approved(task):
                tracking = task["models"]
                offer_data = task["model_offer"]
                index = offer_data["index"]
                if intents is None:
                    tracking.update(
                        planner=planner.protocol,
                        decision=chooser.protocol,
                        planner_model=planner.model
                        if planner.model == "deepseek-flash"
                        else "custom",
                        decision_model=chooser.model
                        if chooser.model == "decision-model"
                        else "custom",
                        planner_requests=1,
                    )
                else:
                    need(index == tracking["decision_requests"], "Unexpected step.")
                    tracking.update(phase="deciding", decision_requests=index + 1)
                engine._save(task)
                pending = True
            else:
                pending = False
        if not pending:
            time.sleep(0.008)
            continue

        start = now()
        try:
            if intents is None:
                plan = task["plan"]
                result, _ = planner.plan(client, planning_goal(plan), plan["count"])
            else:
                options = [
                    Candidate(f"C{i + 1}", label)
                    for i, label in enumerate(offer_data["labels"])
                ]
                options.append(Candidate("STOP", "Stop if no option matches"))
                result = chooser.choose(client, intents[index], options)
        except Exception:
            with engine._lock():
                task = _current(engine, ticket)
                if task:
                    task["models"]["failed_request_ms"] = round(now() - start, 3)
            raise

        duration = round(now() - start, 3)
        with engine._lock():
            task = _current(engine, ticket)
            if not task:
                return
            tracking = task["models"]
            need(task.get("model_offer") == offer_data, "Model choices changed.")
            if intents is None:
                intents = result
                tracking.update(phase="deciding", planning_ms=duration)
            else:
                accepted = (
                    result.id == f"C{offer_data['target'] + 1}"
                    and result.confidence >= MIN_CONFIDENCE
                )
                tracking["decisions"].append(
                    dict(
                        index=index,
                        model=chooser.protocol,
                        id=result.id,
                        confidence=result.confidence,
                        accepted=accepted,
                        elapsed_ms=duration,
                        candidates=len(options),
                    )
                )
                if not accepted:
                    engine._end(
                        task,
                        "failed",
                        "Decision did not confidently match the requested action.",
                    )
                    return
                tracking["phase"] = "executing"
                task.pop("model_offer")
            engine._save(task)
