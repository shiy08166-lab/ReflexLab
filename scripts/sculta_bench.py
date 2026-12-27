"""Run the Sculta tasks in a fresh browser profile. See docs/sculta.md."""

import argparse
import asyncio
import json
from pathlib import Path
import time

from reflexlab.metrics import describe
from reflexlab.modeling import Feature, ORIGIN, operate
from reflexlab.models import Stopped, now
from reflexlab.model_language import PlanningTrace
from reflexlab.providers import ModelDecision
from reflexlab.sculta import Studio, Stdio
from scripts.sculta_tasks import TASKS, grade

TIMEOUT_MS = 150_000


def stock_for(task):
    return Feature("Box base", task.stock) if task.stock else None


def finish(task, studio, elapsed, failure=None, *, grader=grade):
    """Time ends at the return of the first export. Verification is independent."""
    t = now()
    verdict = grader(task.name, studio.folder)
    check_ms = round(now() - t, 3)
    events = list(studio.events)
    final = events[-1] if events else None
    committed = bool(
        studio.exported and final and final["action"] == "export" and final["ok"]
    )
    observed = final["end_ms"] if committed else round(elapsed, 3)
    success = bool(
        not failure and committed and observed <= TIMEOUT_MS and verdict["pass"]
    )
    outcome = (
        "verified"
        if success
        else failure
        or (
            "timeout"
            if observed > TIMEOUT_MS
            else "invalid"
            if committed
            else "incomplete"
        )
    )
    # A step is a published feature, undo or export. Failed edits accrue to the next one.
    stamps = [e["end_ms"] for e in events if e["ok"]] if success else []
    durations = [round(b - a, 3) for a, b in zip([0] + stamps, stamps)]
    return dict(
        task=task.name,
        prompt=task.prompt,
        stock=task.stock,
        events=events,
        success=success,
        outcome=outcome,
        observed_ms=observed,
        total_ms=observed if success else None,
        steps_ms=durations,
        engine_ms=round(sum(e.get("engine_ms", 0) for e in events), 3),
        grading_ms=check_ms,
        grade=verdict,
    )


def summarize(rows, *, tasks=TASKS):
    if not rows:
        raise ValueError("No trials")
    expected = {task.name: task.prompt for task in tasks}
    groups = {}
    for row in rows:
        name = row["task"]
        if name not in expected or row["prompt"] != expected[name]:
            raise ValueError("Unexpected task or prompt")
        trials = groups.setdefault(row["client"], {})
        if name in trials:
            raise ValueError("Duplicate submission")
        if row["success"] != (row["outcome"] == "verified"):
            raise ValueError("Outcome mismatch")
        if row["success"]:
            steps = row["steps_ms"]
            if (
                not row["grade"]["pass"]
                or not steps
                or not all(0 < t <= TIMEOUT_MS for t in steps)
                or not 0 < row["total_ms"] == row["observed_ms"] <= TIMEOUT_MS
                or abs(sum(steps) - row["total_ms"]) > 0.002
            ):
                raise ValueError("Inconsistent completion")
        elif row["total_ms"] is not None or row["steps_ms"]:
            raise ValueError("Incomplete submissions have no completion time")
        trials[name] = row
    if any(set(t) != set(expected) for t in groups.values()):
        raise ValueError("Need one first submission per task per client")
    matched = [k for k in expected if all(t[k]["success"] for t in groups.values())]
    clients = {}
    for client, trials in groups.items():
        good = [r for r in trials.values() if r["success"]]
        clients[client] = dict(
            attempts=len(trials),
            verified=len(good),
            success_rate=len(good) / len(trials),
            task=describe(r["total_ms"] for r in good),
            step=describe(s for r in good for s in r["steps_ms"]),
            engine_per_task=describe(r["engine_ms"] for r in good),
            matched_task=describe(trials[k]["total_ms"] for k in matched),
            matched_step=describe(s for k in matched for s in trials[k]["steps_ms"]),
            fastest=sum(
                trials[k]["total_ms"] == min(t[k]["total_ms"] for t in groups.values())
                for k in matched
            ),
        )
    return dict(matched=matched, clients=clients)


async def execute(
    page,
    studio,
    task,
    client,
    submit=None,
    watchdog=None,
    checkpoint=None,
    *,
    grader=grade,
    decision=None,
):
    """External clients provide a submission callback returning a perf_counter_ns timestamp."""
    if page.url != ORIGIN + "/" or studio.started is not None or studio.events:
        raise Stopped("Expected one unused studio page.")
    if client != "reflexlab" and submit is None:
        raise ValueError("Missing external client.")
    stamp = time.perf_counter_ns() if client == "reflexlab" else submit()
    studio.started = stamp / 1e6
    last = -1
    failure = None
    stop_reason = None
    trace = None
    planning = (
        PlanningTrace() if client == "reflexlab" and decision is not None else None
    )
    try:
        if checkpoint:
            checkpoint(stamp, [])
            last = 0
        async with asyncio.timeout(TIMEOUT_MS / 1000):
            if client == "reflexlab":
                if planning is None:
                    trace = await operate(page, task.prompt)
                else:
                    trace = await operate(
                        page, task.prompt, decision=decision, trace=planning
                    )
            while not studio.exported:
                if (
                    page.is_closed()
                    or page.url != ORIGIN + "/"
                    or len(page.context.pages) != 1
                ):
                    raise Stopped("Workbench closed or another page opened.")
                if watchdog:
                    watchdog()
                if checkpoint and last != len(studio.events):
                    checkpoint(stamp, studio.events)
                    last = len(studio.events)
                await asyncio.sleep(0.025)
    except TimeoutError:
        failure = "timeout"
    except Stopped as exc:
        failure = "stopped"
        # Store a stable category, never raw exception text from external clients.
        if client == "reflexlab" and str(exc) == "Unsupported modeling instruction.":
            stop_reason = "unsupported_instruction"
    record = finish(task, studio, now() - studio.started, failure, grader=grader)
    if stop_reason:
        record["stop_reason"] = stop_reason
    if trace is None and planning is not None:
        trace = dict(planner="stopped", **planning.summary())
    record.update(client=client, start_ns=stamp, planner=trace)
    return record


def decision_usage(rows):
    """Count tasks that used the chooser, including stops after a call."""
    attempts = calls = accepted = interventions = 0
    for row in rows:
        if row["client"] != "reflexlab":
            continue
        trace = row.get("planner")
        if not trace or "decision_calls" not in trace:
            raise ValueError("Missing decision telemetry")
        decisions = trace["decisions"]
        if trace["decision_calls"] != len(decisions):
            raise ValueError("Inconsistent decision telemetry")
        attempts += 1
        interventions += bool(decisions)
        calls += len(decisions)
        accepted += sum(d["accepted"] for d in decisions)
    return dict(
        attempts=attempts,
        interventions=interventions,
        task_intervention_rate=interventions / attempts if attempts else None,
        decision_calls=calls,
        accepted=accepted,
    )


async def main(args):
    from playwright.async_api import async_playwright

    if args.suite == "composition":
        from scripts.sculta_composition import TASKS as tasks, grade as grader
    elif args.suite == "transfer":
        from scripts.sculta_transfer import TASKS as tasks, grade as grader
    else:
        tasks, grader = TASKS, grade

    decision = ModelDecision() if args.decision else None
    if args.manual and decision is not None:
        raise ValueError("Manual mode does not use a decision model.")
    folder = args.output.resolve()
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    if args.codex:
        from scripts.sculta_codex import CodexSculta

        transport = CodexSculta(folder)
    else:
        transport = Stdio(args.server, folder)

    def save(filename, obj):
        (folder / filename).write_text(
            json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )

    results = []
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                executable_path=args.browser, headless=not (args.manual or args.show)
            )
            try:
                for task in tasks:
                    ctx = await browser.new_context(
                        service_workers="block", accept_downloads=False
                    )
                    try:
                        studio = Studio(folder / task.name, transport, stock_for(task))
                        page = await studio.open(ctx)
                        if args.manual:
                            print(task.prompt, flush=True)
                            await asyncio.to_thread(
                                input,
                                "Press Return to start the timer, then complete the task in the studio. ",
                            )
                        row = await execute(
                            page,
                            studio,
                            task,
                            "manual" if args.manual else "reflexlab",
                            time.perf_counter_ns,
                            grader=grader,
                            decision=decision,
                        )
                        save(task.name + ".json", row)
                        print(task.name, row["outcome"], row["observed_ms"], "ms")
                        results.append(row)
                    finally:
                        await ctx.close()
            finally:
                await browser.close()
    finally:
        if args.codex:
            transport.close()
    summary = summarize(results, tasks=tasks)
    if args.decision:
        summary["decision"] = decision_usage(results)
    save("summary.json", summary)
    print(json.dumps(summary, indent=2))
    if not all(r["success"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=("original", "transfer", "composition"),
        default="original",
        help="Select the original, transfer or ten-feature composition tasks",
    )
    parser.add_argument(
        "--decision",
        action="store_true",
        help="Ask Qwen to classify unresolved feature terms with local dimensions only",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--server", type=Path, help="Path to the native sculta-mcp executable"
    )
    mode.add_argument(
        "--codex",
        action="store_true",
        help="Use the Sculta server registered in Codex CLI instead",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New private result folder under the allowed root",
    )
    parser.add_argument(
        "--browser", help="Optional path to Chromium or Chrome for Testing"
    )
    parser.add_argument(
        "--manual", action="store_true", help="Operate the same UI yourself"
    )
    parser.add_argument(
        "--show", action="store_true", help="Show the browser while ReflexLab runs"
    )
    asyncio.run(main(parser.parse_args()))
