"""Run a checked modeling plan through the visible Sculta Studio controls."""

from __future__ import annotations

import asyncio
import re

from .catalog_locator import Locator, normalize
from .models import Candidate, LocalRanker, Stopped, now
from .model_geometry import Feature, DIMS as DIMS
from .model_language import (
    FINISH as FINISH,
    PREFIX as PREFIX,
    PlanningTrace,
    plan as plan,
)

ORIGIN = "https://studio.test"
EXPORT = "Export STL + PNG"


async def operate(page, instruction: str, *, decision=None, trace=None):
    """Use the same UI a person sees. No direct engine calls or page writes."""
    locator = Locator(page, ORIGIN)
    ranker = LocalRanker()
    choices = []
    started = now()

    async def press(label):
        if page.url != ORIGIN + "/":
            raise Stopped("Unexpected workbench address.")
        labels = await page.locator("button:visible:enabled").all_inner_texts()
        candidates = [Candidate(str(i), text.strip()) for i, text in enumerate(labels)]
        if not candidates:
            raise Stopped("No buttons available.")
        match = ranker.choose(label, candidates)
        target = candidates[int(match.id)].label
        if normalize(target) != normalize(label):
            raise Stopped("No exact control match.")
        node, expected = await locator.locate("filter", target, timeout_ms=3500)
        try:
            await locator.verify_control(node, "filter", expected)
            await node.click(timeout=3500)
        finally:
            await node.dispose()
        choices.append(
            dict(
                button=label,
                via=locator.trace[-1]["via"],
                rank_ms=round(match.milliseconds, 3),
            )
        )

    try:
        steps = page.get_by_role("list", name="Features").get_by_role("listitem")
        count = await steps.count()
        stock = None
        if count:
            labels = (await steps.first.inner_text()).splitlines()
            if count != 1 or labels[0] != "Box base" or len(labels) != 2:
                raise Stopped("Unexpected starting model.")
            stock = Feature(labels[0], tuple(float(x) for x in labels[1].split(", ")))
        planning = now()
        trace = trace if trace is not None else PlanningTrace()
        if decision is None:
            operations = plan(instruction, stock, trace=trace)
        else:
            # A chooser can do network I/O. Keep browser callbacks responsive.
            operations = await asyncio.to_thread(
                plan, instruction, stock, decision=decision, trace=trace
            )
        parse_ms = now() - planning
        for item in operations:
            await press(item.kind)
            field = page.get_by_role("textbox", name="Dimensions", exact=True)
            if page.url != ORIGIN + "/" or await field.count() != 1:
                raise Stopped("No unique dimension field.")
            await field.fill(item.text(), timeout=3500)
            if await field.input_value() != item.text():
                raise Stopped("Unexpected field value.")
            await press("Apply feature")
            await (
                page.get_by_role("status")
                .filter(has_text=re.compile(r"^(Ready|Check)"))
                .wait_for(timeout=15000)
            )
            if await steps.count() != count + 1 or (
                await steps.last.inner_text()
            ).splitlines() != [item.kind, item.text()]:
                raise Stopped("Feature did not appear as requested.")
            count += 1
        await press(EXPORT)
        return dict(
            planner="assisted-constraints" if trace.decisions else "local-constraints",
            **trace.summary(),
            decision=ranker.model,
            parse_ms=round(parse_ms, 3),
            choices=choices,
            submitted_ms=round(now() - started, 3),
        )
    finally:
        await locator.close()
