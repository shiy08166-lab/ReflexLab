"""Benchmark orchestrator: actual native clicks, explicit model and fallback paths."""

from __future__ import annotations

import random
from dataclasses import asdict
from typing import Any

from .metrics import workflow_summary
from .models import Candidate, Stopped, now
from .tasks import TASKS


def run_workflows(
    fixture: Any,
    decision: Any,
    planner: Any,
    repeats: int,
    threshold: float,
    seed: int,
    stepwise: bool = False,
    *,
    exact=False,
    paired=False,
    repeat_offset=0,
) -> dict:
    rng = random.Random(seed)
    task_rows, stage_rows = [], []
    fatal = None
    for repeat in range(repeat_offset + repeats):
        order = list(TASKS)
        rng.shuffle(order)
        if repeat < repeat_offset:
            continue
        for task in order:
            started = now()
            task_rec = {
                "task": task.name,
                "repeat": repeat,
                "goal": task.goal,
                "success": False,
                "elapsed_ms": None,
                "planning_ms": None,
                "expected_stages": len(task.stages),
                "stages_verified": 0,
            }
            try:
                fixture.set_status(f"Planning · {task.name} · Escape cancels")
                fixture.show_choices([], task.goal)
                if stepwise or planner is None:
                    intents = [
                        s.correct_label if exact else s.reference_intent
                        for s in task.stages
                    ]
                    planning_ms = 0.0
                else:
                    intents, planning_ms = planner.plan(task.goal, len(task.stages))
                task_rec["planning_ms"] = planning_ms
                task_rec["intents"] = []
                for index, (stage, intent) in enumerate(zip(task.stages, intents)):
                    task_rec["intents"].append(intent)
                    stage_clock = now()
                    fixture.set_status(
                        f"{task.name} · step {index + 1}/{len(task.stages)}"
                    )
                    labels = list(stage.labels)
                    # Keep each paired layout independent of early stops in earlier tasks.
                    if paired:
                        random.Random(f"{seed}/{repeat}/{task.name}/{index}").shuffle(
                            labels
                        )
                    else:
                        rng.shuffle(labels)
                    candidates = [
                        Candidate(f"C{i + 1}", label) for i, label in enumerate(labels)
                    ]
                    expected = next(
                        c.id for c in candidates if c.label == stage.correct_label
                    )
                    start = fixture.show_choices(candidates, intent)
                    rec = {
                        "task": task.name,
                        "repeat": repeat,
                        "index": index,
                        "intent": intent,
                        "visible_candidates": [asdict(c) for c in candidates],
                        "expected_id": expected,
                        "fallback": False,
                        "success": False,
                        "first_click_attempted": False,
                        "first_click_correct": False,
                        "incorrect_clicks": 0,
                        "attempts": [],
                        "elapsed_ms": None,
                    }
                    first = None
                    try:
                        if stepwise:
                            if planner is None:
                                raise RuntimeError("stepwise requires a real planner")
                            first = planner.choose(
                                f"Original goal: {task.goal}. Current stage {index + 1}. Select the correct action.",
                                candidates,
                            )
                        else:
                            first = (
                                decision.choose(
                                    intent, candidates, image=fixture.capture()
                                )
                                if getattr(decision, "requires_image", False)
                                else decision.choose(intent, candidates)
                            )
                        rec["decision"] = asdict(first)
                    except (Stopped, KeyboardInterrupt):
                        raise
                    except Exception as exc:
                        rec["decision_error"] = type(exc).__name__

                    if first and (stepwise or first.confidence >= threshold):
                        rec["first_click_attempted"] = True
                        actual, receipt = fixture.click_choice(first.id)
                        correct = actual == expected
                        rec["first_click_correct"] = correct
                        rec["incorrect_clicks"] += int(
                            actual is not None and not correct
                        )
                        rec["attempts"].append(
                            {
                                "source": first.model,
                                "requested": first.id,
                                "received": actual,
                                "verified": correct,
                                "latency_from_draw_ms": receipt - start
                                if receipt
                                else None,
                            }
                        )
                        rec["success"] = correct

                    if not rec["success"] and not stepwise and planner is not None:
                        # The controlled fixture supplies independent expected-result verification.
                        # The answer ID is never passed to the planner. Wrong candidate IDs can be eliminated.
                        rec["fallback"] = True
                        remaining = [
                            c
                            for c in candidates
                            if not any(
                                a["received"] == c.id and not a["verified"]
                                for a in rec["attempts"]
                            )
                        ]
                        try:
                            fallback_intent = (
                                f"Original task: {task.goal}. Current stage {index + 1} "
                                f"of {len(task.stages)}. Planned intent: {intent}. "
                                "Earlier attempt was uncertain or did not pass verification. "
                                "Select the correct remaining visible control."
                            )
                            fallback = planner.choose(fallback_intent, remaining)
                            rec["fallback_decision"] = asdict(fallback)
                            actual, receipt = fixture.click_choice(fallback.id)
                            correct = actual == expected
                            rec["incorrect_clicks"] += int(
                                actual is not None and not correct
                            )
                            rec["attempts"].append(
                                {
                                    "source": fallback.model,
                                    "requested": fallback.id,
                                    "received": actual,
                                    "verified": correct,
                                    "latency_from_draw_ms": receipt - start
                                    if receipt
                                    else None,
                                }
                            )
                            rec["success"] = correct
                        except (Stopped, KeyboardInterrupt):
                            raise
                        except Exception as exc:
                            rec["fallback_error"] = type(exc).__name__
                            # Stop when the fallback is unavailable.
                            fatal = rec["fallback_error"]
                    rec["elapsed_ms"] = now() - stage_clock
                    stage_rows.append(rec)
                    task_rec["stages_verified"] += int(rec["success"])
                    if not rec["success"]:
                        break
                task_rec["success"] = task_rec["stages_verified"] == len(task.stages)
            except Stopped as exc:
                fatal = type(exc).__name__
                task_rec["error"] = fatal
            except Exception as exc:
                fatal = type(exc).__name__
                task_rec["error"] = fatal
            task_rec["elapsed_ms"] = now() - started
            task_rows.append(task_rec)
            if fatal:
                break
        if fatal:
            break
    return {
        "decision": getattr(decision, "model", None),
        "stepwise": stepwise,
        "threshold": threshold,
        "repeats": repeats,
        "expected_tasks": repeats * len(TASKS),
        "completed": fatal is None and len(task_rows) == repeats * len(TASKS),
        "error": fatal,
        "metrics": workflow_summary(task_rows, stage_rows),
        "tasks": task_rows,
        "stages": stage_rows,
    }
