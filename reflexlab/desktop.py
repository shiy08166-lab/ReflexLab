"""One Chrome task per user. The Mac panel, native host and MCP share a guarded local record."""

from __future__ import annotations

import fcntl
import json
import math
import os
import secrets
import time
from contextlib import contextmanager
from pathlib import Path

from . import live_models
from .catalog_commands import catalog_plan
from .drag import DRAG_SPEEDS, admit, drag_plan
from .metrics import describe
from .models import Stopped, now
from .pointer import SPEEDS
from .shopping import ACTIONS, FILTERS, need, parse_goal, search_url, verified_step

LIVE = {"running", "paused"}
EXTENSION = "ghdeaeeghjleimjholnmahbnknpbiggm"
HOST = "lab.reflexlab.desktop"
HOME = Path.home() / "Library/Application Support/ReflexLab"


def page_times(receipt):
    """Allow only numeric diagnostics, with no document contents or request parameters."""
    data = receipt.get("timing")
    if not isinstance(data, dict):
        return {}
    allow = {
        "format",
        "checks",
        "location_ms",
        "inspection_ms",
        "verified_ms",
        "page_age_ms",
        "response_start_ms",
        "response_end_ms",
        "interactive_ms",
        "catalog_requested",
        "catalog_resolved",
        "catalog_unavailable",
        "catalog_ms",
        "catalog_match",
        "preview_start_ms",
        "preview_lead_ms",
        "preview_reused",
        "promote_ms",
    }
    return {
        k: round(v, 3)
        for k, v in data.items()
        if k in allow
        and type(v) in (int, float)
        and 0 <= v <= 3600000
        and math.isfinite(v)
    }


def atomic(path, value):
    temp = path.with_suffix(".writing")
    with temp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, allow_nan=False)
    temp.replace(path)


class Desktop:
    """Single writer at a time. Old receipts never advance a later task."""

    def __init__(
        self, root=HOME, launch=None, launch_catalog=None, *, dedicated_store=False
    ):
        self.root = Path(root)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.root / "current.json"
        self.launch = launch
        self.launch_catalog = launch_catalog
        self.dedicated_store = dedicated_store

    @contextmanager
    def _lock(self):
        with (self.root / "control.lock").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def online(self, name="host"):
        try:
            with (self.root / (name + ".lock")).open("a") as f:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return False
        except BlockingIOError:
            return True

    def _save(self, task):
        atomic(self.path, task)
        if task["phase"] not in LIVE:
            out = self.root / "runs"
            out.mkdir(mode=0o700, exist_ok=True)
            atomic(out / (task["id"] + ".json"), task)

    def _end(self, task, phase, reason=""):
        task.update(
            phase=phase,
            error=reason,
            finished=time.time(),
            total_ms=round(now() - task["begin"], 3),
            latency=describe(s["elapsed_ms"] for s in task["steps"]),
        )
        live_models.finish(task)
        self._save(task)

    def _advance(self, task, step, end, observation=None):
        live_models.record_step(task, step)
        task["steps"].append(step)
        if len(task["steps"]) == task["plan"]["count"]:
            self._end(task, "done")
            return
        task.update(stage_begin=end)
        if "models" in task:
            try:
                live_models.offer(task, observation)
            except Stopped as exc:
                self._end(task, "failed", str(exc))
                return
        self._save(task)

    def _load(self):
        task = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"phase": "idle"}
        )
        if task["phase"] in LIVE:
            catalog = task.get("engine") in ("catalog", "drag")
            elapsed = now() - task["stage_begin"]
            if task.get("model_ticket") and not self.online(
                "models-" + task["model_ticket"]
            ):
                self._end(task, "failed", "The local model worker disconnected.")
            elif elapsed < 0 or time.time() - task["created"] > 3600:
                self._end(task, "failed", "Task expired. Start again.")
            elif (
                task["phase"] == "running" and not task.get("owner") and elapsed > 15000
            ):
                self._end(
                    task,
                    "failed",
                    "Drag workspace did not connect."
                    if task.get("engine") == "drag"
                    else "Catalog browser did not connect. Check the desktop installation."
                    if catalog
                    else "Extension did not connect. Check Chrome and the ReflexLab extension.",
                )
            elif task["phase"] == "running" and elapsed > 85000:
                self._end(
                    task,
                    "failed",
                    "Page or extension timeout. Check Chrome and try again.",
                )
            elif task.get("owner") and not self.online(
                "job-" + task["id"] if catalog else "host"
            ):
                self._end(
                    task,
                    "failed",
                    "Drag workspace disconnected. Check the document."
                    if task.get("engine") == "drag"
                    else "Chrome disconnected. Check the visible tab before restarting.",
                )
        return task

    def drag_ready(self):
        if self.online("drag-ready"):
            path = self.root / "drag-ready.json"
            if path.exists():
                return json.loads(path.read_text())
        return None

    def _view(self, task):
        fields = (
            "id",
            "phase",
            "plan",
            "source",
            "steps",
            "error",
            "total_ms",
            "latency",
            "created",
            "engine",
            "parse_ms",
            "prepared",
            "failed_step",
            "pointer_speed",
            "pause_reason",
            "takeover_cause",
            "models",
        )
        grant = live_models.ready(self)
        connected = self.online()
        if task.get("engine") in ("catalog", "drag") and task["phase"] in LIVE:
            connected = bool(task.get("owner"))
        return {k: task[k] for k in fields if k in task} | {
            "connected": connected,
            "model_ready": (grant or {}).get("source"),
            "model_policy": grant.get("policy", "serial") if grant else None,
            "catalog_available": self.launch_catalog is not None,
            "drag_speed": (self.drag_ready() or {}).get("speed"),
        }

    def request(
        self,
        method,
        *,
        goal=None,
        task_id=None,
        source="desktop",
        pointer_speed=None,
        models=None,
    ):
        with self._lock():
            task = self._load()
            if method == "status":
                if task_id is not None and task_id != task.get("id"):
                    need(
                        isinstance(task_id, str)
                        and len(task_id) == 16
                        and all(c in "0123456789abcdef" for c in task_id),
                        "Invalid task ID.",
                    )
                    history = self.root / "runs" / (task_id + ".json")
                    need(history.is_file(), "Unknown task.")
                    task = json.loads(history.read_text())
                return self._view(task)
            if method in ("run", "drag"):
                need(
                    task["phase"] not in LIVE,
                    "A task is active. Finish or stop it first.",
                )
                start = now()
                need(models in (None, "live"), "Invalid model mode.")
                grant = live_models.require_grant(self, source) if models else None
                dragging = method == "drag"
                plan = drag_plan(goal) if dragging else catalog_plan(goal)
                generic = not dragging and plan is not None
                if dragging:
                    session = self.drag_ready()
                    admit(session, plan, pointer_speed)
                elif generic:
                    need(
                        self.launch_catalog is not None,
                        "Install the dedicated catalog browser to run this task.",
                    )
                else:
                    plan = parse_goal(
                        goal,
                        include_defaults=bool(
                            grant and grant.get("policy") == "adaptive"
                        ),
                    )
                if pointer_speed is not None:
                    need(
                        (generic or dragging)
                        and source == "desktop"
                        and isinstance(pointer_speed, str)
                        and pointer_speed in (DRAG_SPEEDS if dragging else SPEEDS),
                        "Choose a named catalog and a valid native pointer speed.",
                    )
                parse_ms = round(now() - start, 3)
                task = dict(
                    id=secrets.token_hex(8),
                    phase="running",
                    source=source,
                    plan=plan,
                    created=time.time(),
                    begin=start,
                    stage_begin=start,
                    steps=[],
                    events=[],
                )
                if dragging:
                    task.update(
                        engine="drag",
                        prepared=True,
                        parse_ms=parse_ms,
                        drag_session=session["id"],
                        pointer_speed=session["speed"],
                    )
                elif generic:
                    ready = self.online("ready-" + plan["site"])
                    task.update(engine="catalog", parse_ms=parse_ms, prepared=ready)
                    if ready:
                        for speed in SPEEDS:
                            if self.online("pointer-" + plan["site"] + "-" + speed):
                                need(
                                    pointer_speed in (None, speed),
                                    "Choose the prepared window's pointer speed.",
                                )
                                pointer_speed = speed
                                break
                    if pointer_speed:
                        task["pointer_speed"] = pointer_speed
                    if not ready:
                        self.launch_catalog(task["id"])
                elif not self.online() and self.launch:
                    self.launch()
                # Finish local checks first. Workers can only claim the saved task
                # after we release this lock. A rejected launch spends no grant.
                if grant:
                    live_models.bind(
                        self, task, grant, session["files"] if dragging else None
                    )
                if dragging:
                    (self.root / "drag-ready.json").unlink()
            else:
                need(
                    task["phase"] in LIVE and task_id == task["id"],
                    "No matching active task.",
                )
                phase = task["phase"]
                stamp = now()
                if method == "pause" and phase == "running":
                    task.update(phase="paused", paused_at=stamp)
                elif method == "resume" and phase == "paused":
                    task.pop("pause_reason", None)
                    task.pop("takeover_cause", None)
                    task["stage_begin"] += stamp - task.pop("paused_at")
                    task["phase"] = "running"
                elif method == "stop":
                    task["events"].append(
                        {"action": "stop", "at_ms": stamp - task["begin"]}
                    )
                    self._end(task, "stopped")
                    return self._view(task)
                else:
                    raise Stopped("Invalid task transition.")
                task["events"].append(
                    {"action": method, "at_ms": stamp - task["begin"]}
                )
            self._save(task)
            return self._view(task)

    def exchange(self, owner, receipt=None):
        """Only the connected native host may claim a running step and supply a receipt."""
        with self._lock():
            t = self._load()
            if t["phase"] not in LIVE or t.get("engine") in ("catalog", "drag"):
                return {"phase": "idle"}
            if t.get("owner") not in (None, owner):
                self._end(
                    t, "failed", "Extension restarted. Check the tab before retrying."
                )
                return {"phase": "idle"}
            if not t.get("owner"):
                t["owner"] = owner
                self._save(t)
            i = len(t["steps"])
            envelope = {"id": t["id"], "index": i}
            if not live_models.approved(t):
                return dict(envelope, phase="deciding")
            if (
                receipt
                and type(receipt.get("index")) is int
                and all(receipt.get(k) == v for k, v in envelope.items())
            ):
                # Hold an in-flight receipt across pause. Never dispatch the next step early.
                if t["phase"] == "paused":
                    return dict(envelope, phase="paused")
                diagnostic = page_times(receipt)
                try:
                    if "error" in receipt:
                        messages = {
                            "tab": "Task tab closed or changed.",
                            "timeout": "Timed out waiting for a verified page.",
                            "changed": "Page or selection changed. Start again.",
                            "permission": "Chrome could not access this store. Check extension permissions.",
                            "unavailable": "No matching product or category was found.",
                        }
                        raise Stopped(
                            messages.get(
                                receipt["error"], "Chrome could not complete this step."
                            )
                        )
                    step = verified_step(
                        t["plan"],
                        i,
                        receipt.get("observation"),
                        t["steps"],
                        local="models" not in t,
                    )
                except (Stopped, ValueError, TypeError, KeyError, IndexError) as e:
                    t["failed_step"] = {
                        "action": ACTIONS[i],
                        "timing": diagnostic,
                        "elapsed_ms": round(now() - t["stage_begin"], 3),
                    }
                    self._end(
                        t,
                        "failed",
                        str(e) if isinstance(e, Stopped) else "Invalid page receipt.",
                    )
                    return {"phase": "idle"}
                end = now()
                step.update(
                    action=ACTIONS[i],
                    elapsed_ms=round(end - t["stage_begin"], 3),
                    timing=diagnostic,
                )
                self._advance(t, step, end, receipt["observation"])
                if t["phase"] not in LIVE:
                    return {"phase": "idle"}
                i += 1
                if not live_models.approved(t):
                    return dict(id=t["id"], index=i, phase="deciding")
            p = t["plan"]
            command = dict(
                id=t["id"],
                index=i,
                phase=t["phase"],
                site=p["site"],
                search=search_url(p),
                category=p["category"],
                code=FILTERS[p["category"]],
                position=p["position"],
            )
            # Only a dedicated host may start a prediction, and only after
            # local admission of a fully specified, on-demand task.
            if (
                i == 0
                and self.dedicated_store
                and t["phase"] == "running"
                and p["site"] == "apple-us"
                and p["category"] == "Accessories"
                and p["count"] == 3
                and not p.get("defaults")
                and t.get("models", {}).get("policy") == "adaptive"
            ):
                command["catalogQuery"] = p["query"]
            if i == 2:
                command.update(
                    target=t["steps"][1]["target"], title=t["steps"][1]["title"]
                )
            return command


def host_lock(root, name="host"):
    # The native process holds this descriptor for the lifetime of the Chrome port.
    lock = (root / (name + ".lock")).open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise
    return lock


def child_environment():
    allowed = (
        "HOME",
        "LANG",
        "PATH",
        "TMPDIR",
        "USER",
        "LOGNAME",
        "__CF_USER_TEXT_ENCODING",
    )
    return {k: os.environ[k] for k in allowed if k in os.environ}
