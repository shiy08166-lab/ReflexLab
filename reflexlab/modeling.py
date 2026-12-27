"""A bounded English planner for the local Sculta workbench.

The planner receives a prompt and the visible starting stock. It never reads
case IDs, reference meshes, the grader, output files or the rendering bridge.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .catalog_locator import Locator, normalize
from .models import Candidate, LocalRanker, Stopped, now

ORIGIN = "https://studio.test"
DIMS = {
    "Round base": ("Diameter", "Height"),
    "Box base": ("Width", "Depth", "Height"),
    "Raised pad": ("Width", "Depth", "Height", "X", "Y"),
    "Pocket": ("Width", "Depth", "Cut depth", "X", "Y"),
    "Through hole": ("Diameter", "X", "Y"),
}
EXPORT = "Export STL + PNG"
PREFIX = "Use only the visible controls of Sculta Studio in Chrome for Testing. "
FINISH = " Click Export STL + PNG once, then stop. No scripts, other tabs or apps."
N = r"(-?\d{1,3}(?:\.\d{1,2})?)"
XY = rf"(?:at x ?{N},? y ?{N}|at the cent(?:er|re)|at the center of the pad)"
RULES = {
    "Round base": rf"(?:create|make) a round base {N} mm in diameter and {N} mm (?:high|thick)",
    "Box base": rf"(?:create|make) a (?:box|rectangular) base {N} x {N} x {N} mm",
    "Keep": rf"keep the existing {N} x {N} x {N} mm (?:box|rectangular) base",
    "Raised pad": rf"add a (?:raised )?pad {N} x {N} x {N} mm {XY}",
    "Pocket": rf"cut a (?:rectangular )?pocket {N} x {N} mm,? {N} mm deep,? {XY}",
    "Through hole": rf"drill a through hole {N} mm in diameter {XY}",
}


@dataclass(frozen=True)
class Feature:
    kind: str
    values: tuple[float, ...]

    def text(self):
        return ", ".join(f"{n:g}" for n in self.values)

    def validate(self):
        if self.kind not in DIMS or len(self.values) != len(DIMS[self.kind]):
            raise Stopped("Unexpected feature or number of dimensions.")
        for name, n in zip(DIMS[self.kind], self.values, strict=True):
            minimum = -250 if name in ("X", "Y") else 0.1
            if not minimum <= n <= 250:
                raise Stopped("Check the dimensions and offsets in millimeters.")
        return self


def plan(instruction: str, existing: Feature | None = None) -> list[Feature]:
    text = instruction.strip()
    if text.startswith(PREFIX) and text.endswith(FINISH):
        text = text[len(PREFIX) : -len(FINISH)]
    text = " ".join(text.casefold().replace("×", "x").split()).rstrip(".")
    actions = []
    pad = None
    for i, sentence in enumerate(re.split(r"\.\s+|;\s*", text)):
        for kind, pattern in RULES.items():
            match = re.fullmatch(pattern, sentence)
            if match:
                break
        else:
            raise Stopped("Unsupported modeling instruction.")
        values = tuple(float(x) for x in match.groups() if x is not None)
        if (i == 0) != (kind in ("Round base", "Box base", "Keep")):
            raise Stopped("Start with one base.")
        if kind == "Keep":
            if existing != Feature("Box base", values).validate():
                raise Stopped("Visible stock does not match the instruction.")
            continue
        if i == 0 and existing is not None:
            raise Stopped("Cannot replace existing stock.")
        if sentence.endswith("of the pad"):
            if pad is None:
                raise Stopped("Missing pad center.")
            values += pad
        elif sentence.endswith(("at the center", "at the centre")):
            values += (0.0, 0.0)
        if kind == "Raised pad":
            pad = values[-2:]
        actions.append(Feature(kind, values).validate())
    if not actions or len(actions) + int(existing is not None) > 10:
        raise Stopped("Expected a small, nonempty modeling task.")
    return actions


async def operate(page, instruction: str):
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
        decision = ranker.choose(label, candidates)
        target = candidates[int(decision.id)].label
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
                rank_ms=round(decision.milliseconds, 3),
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
        operations = plan(instruction, stock)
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
            planner="local-grammar",
            decision=ranker.model,
            parse_ms=round(parse_ms, 3),
            choices=choices,
            submitted_ms=round(now() - started, 3),
        )
    finally:
        await locator.close()
