"""Built-in fixture only. The trial never loads credentials from the machine."""

from types import SimpleNamespace

from .core import Memory, workflow
from .metrics import describe
from .models import Candidate, now
from .trial_models import model_pair
from .tasks import TASKS


def local_demo():
    run = workflow(
        SimpleNamespace(
            mode="offline", repeats=1, threshold=0.8, seed=1729, lexical=False
        ),
        None,
    )
    return {
        "result": "local",
        "passed": run["metrics"]["task_successes"],
        "total": run["expected_tasks"],
        "verified": run["metrics"]["stages_verified"],
        "steps": len(run["stages"]),
        "mean": run["metrics"]["all_stage_latency"]["mean_ms"],
    }


def provider_demo(request, client):
    """One synthetic goal. No replay, retries, fallback calls or desktop input."""
    planner, chooser = model_pair(request)
    task = TASKS[0]
    intents, _ = planner.plan(client, task.goal, len(task.stages))
    fixture = Memory()
    durations = []
    verified = 0
    for stage, intent in zip(task.stages, intents, strict=True):
        start = now()
        candidates = [
            Candidate(f"C{i + 1}", text) for i, text in enumerate(stage.labels)
        ]
        fixture.show_choices(candidates, intent)
        decision = chooser.choose(client, intent, candidates)
        if decision.confidence >= 0.8:
            selected, _ = fixture.click_choice(decision.id)
            verified += int(
                any(
                    c.id == selected and c.label == stage.correct_label
                    for c in candidates
                )
            )
        durations.append(now() - start)
    return {
        "result": "cloud",
        "passed": int(verified == len(task.stages)),
        "total": 1,
        "verified": verified,
        "steps": len(task.stages),
        "mean": describe(durations)["mean_ms"],
    }


def cloud_demo(request):
    import httpx

    with httpx.Client(timeout=12, follow_redirects=False, trust_env=False) as client:
        return provider_demo(request, client)
