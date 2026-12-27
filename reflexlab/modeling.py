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
    prepare,
    complete,
    plan as plan,
)

ORIGIN = "https://studio.test"
EXPORT = "Export STL + PNG"


async def predict_while_reading(instruction, read_stock, trace):
    """Start only local work at handoff. Never speculate about the stock."""

    def predict():
        started = now()
        result = prepare(instruction)
        return result, started, now()

    # Wait for both tasks even if one failed. No browser, cache or provider
    # operation is available to the prediction worker.
    async def read():
        started = now()
        stock = await read_stock()
        return stock, started, now()

    predicted, observed = await asyncio.gather(
        asyncio.to_thread(predict), read(), return_exceptions=True
    )
    for result in (observed, predicted):
        if isinstance(result, BaseException):
            raise result
    draft, a, b = predicted
    stock, c, d = observed
    trace.prediction = dict(
        local_ms=round(b - a, 3),
        read_stock_ms=round(d - c, 3),
        overlap_ms=round(max(0, min(b, d) - max(a, c)), 3),
    )
    return draft, stock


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

    steps = page.get_by_role("list", name="Features").get_by_role("listitem")

    async def read_stock():
        count = await steps.count()
        stock = None
        if count:
            labels = (await steps.first.inner_text()).splitlines()
            if count != 1 or labels[0] != "Box base" or len(labels) != 2:
                raise Stopped("Unexpected starting model.")
            stock = Feature(labels[0], tuple(float(x) for x in labels[1].split(", ")))
        return stock

    try:
        planning = now()
        trace = trace if trace is not None else PlanningTrace()
        prepared, stock = await predict_while_reading(instruction, read_stock, trace)
        count = int(stock is not None)
        if decision is not None and any(e.via == "unresolved" for e in prepared[1]):
            operations = await asyncio.to_thread(
                complete, prepared, stock, decision, trace
            )
        else:
            operations = complete(prepared, stock, decision, trace)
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
