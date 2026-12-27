"""Compose bounded English modeling instructions into validated geometric edits.

Local interpretation always runs first. The optional chooser may select an
operation for an unfamiliar term. It cannot provide code, numbers or positions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re

from .model_geometry import Feature, LIMIT, solve
from .model_layout import COUNT, N, integer, placement
from .models import Candidate, Stopped, now

PREFIX = "Use only the visible controls of Sculta Studio in Chrome for Testing. "
FINISH = " Click Export STL + PNG once, then stop. No scripts, other tabs or apps."
_UNSUPPORTED = "Unsupported modeling instruction."
_VERBS = r"make|build|create|form|use|keep|retain|start with|add|place|lay out|cut|drill|bore|mill|carve|machine|put|arrange"
_BOX = r"(?:(?:rectangular|box|flat) )?(?:plate|base|block|stock)"
_DISC = r"(?:round base|circular base|round plate|circular plate|disk|disc)"
_RECT = rf"({N})(?: mm)? x ({N})(?: mm)? x ({N}) mm"
_RECESS = rf"({N})(?: mm)? x ({N}) mm,? ({N}) mm deep"
_DIAMETER = rf"(?:diameter (?:of )?|ø ?)?({N}) mm(?: diameter)?"
_HEIGHT = rf"(?:height (?:of )?|thickness (?:of )?)?({N}) mm(?: high| tall| thick)?"
_SHAPES = {
    "Raised pad": r"(?:(?:raised|rectangular) )?(?:pads?|boss(?:es)?|platforms?|pedestals?)",
    "Pocket": r"(?:(?:rectangular|recessed) )?(?:pockets?|recess(?:es)?|cavit(?:y|ies))",
    "Through hole": r"(?:(?:through|thru)[ -])?(?:hole|bore)s?",
}
_DESCRIPTIONS = {
    "Raised pad": "Add a raised rectangular solid on top of the base.",
    "Pocket": "Remove a rectangular recess, keeping a floor.",
    "Through hole": "Drill a cylindrical opening through all material.",
}


@dataclass
class PlanningTrace:
    local_clauses: int = 0
    layouts: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    solve_ms: float = 0.0

    def summary(self):
        return dict(
            local_clauses=self.local_clauses,
            layouts=self.layouts,
            decision_calls=len(self.decisions),
            decisions=self.decisions,
            solver_ms=round(self.solve_ms, 3),
        )


def _clauses(instruction):
    if not isinstance(instruction, str) or not 0 < len(instruction) <= 4096:
        raise Stopped(_UNSUPPORTED)
    text = instruction.strip()
    if text.startswith(PREFIX) and text.endswith(FINISH):
        text = text[len(PREFIX) : -len(FINISH)]
    text = text.casefold().replace("×", "x").replace("−", "-")
    text = re.sub(r"\bcentre(d)?\b", lambda m: "centered" if m[1] else "center", text)
    text = re.sub(r"(?<=\d)\s*(?:mm|millimet(?:er|re)s?)\b", " mm", text)
    text = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " x ", text)
    text = text.replace(" in diameter", " diameter").replace(" in radius", " radius")
    text = re.sub(rf",? (?:and )?(?:then |and )(?=(?:{_VERBS})\b)", ";", text)
    text = re.sub(r"[\r\n]+", ";", text)
    parts = [s.strip() for s in re.split(r"\.\s+|;\s*", text) if s.strip()]
    if not parts or len(parts) > LIMIT:
        raise Stopped("Expected a small, nonempty modeling task.")
    for raw in parts:
        sentence = " ".join(raw.removesuffix(".").split()).removeprefix("then ")
        m = re.fullmatch(rf"({_VERBS}) (?:(?:a|an|the) )?(.+)", sentence)
        if not m:
            raise Stopped(_UNSUPPORTED)
        yield sentence, m[1], m[2]


def _sized(body, noun, size):
    """Accept natural size-before-noun and noun-before-size word orders."""
    return re.fullmatch(
        rf"{noun} (?:measuring |of |with (?:a )?)?{size}", body
    ) or re.fullmatch(rf"{size} {noun}", body)


def _base(verb, body, existing):
    if verb not in (
        "make",
        "build",
        "create",
        "form",
        "start with",
        "use",
        "keep",
        "retain",
    ):
        raise Stopped("Start with one base.")
    body = body.removeprefix("existing ")
    box = _sized(body, _BOX, _RECT)
    disc = _sized(body, _DISC, rf"{_DIAMETER}(?: and |, | x )(?:a )?{_HEIGHT}")
    if not box and not disc:
        raise Stopped(_UNSUPPORTED)
    stock = Feature(
        "Box base" if box else "Round base", tuple(map(float, (box or disc).groups()))
    ).validate()
    if verb in ("keep", "retain") or (existing and verb in ("start with", "use")):
        if stock != existing:
            raise Stopped("Visible stock does not match the instruction.")
    elif existing is not None:
        raise Stopped("Cannot replace existing stock.")
    return stock


def _split_edit(body):
    number = 1
    m = re.match(rf"({COUNT}) (?!mm\b|x )", body)
    if m:
        number = integer(m[1])
        body = body[m.end() :]
    if not 1 <= number < LIMIT:
        raise Stopped("Invalid number of features.")
    body = re.sub(r"^(?:equally|evenly|uniformly) spaced ", "", body)
    # A placement clause follows the feature's local dimensions.
    loc = re.search(
        rf",? (?=(?:at|on|along|around|in|from|centered|evenly|equally|uniformly|{N} mm (?:left of|right of|above|below))\b)",
        body,
    )
    if not loc:
        raise Stopped("A feature needs a position.")
    head = body[: loc.start()]
    if (
        re.search(
            r"\b(?:pads|holes|bores|bosses|platforms|pockets|recesses|cavities)\b", head
        )
        and number == 1
    ):
        raise Stopped("A repeated feature needs a count.")
    return head, body[loc.end() :], number


def _interpret(head):
    for kind, noun in _SHAPES.items():
        sizes = {
            "Raised pad": (_RECT,),
            "Pocket": (_RECESS, _RECT),
            "Through hole": (_DIAMETER,),
        }[kind]
        for size in sizes:
            match = _sized(head, noun, size)
            if match:
                return kind, tuple(map(float, match.groups()))
    return None


def _options(head):
    # Only a short noun phrase is unresolved. Never ask a remote model to
    # invent missing measurements or repair contradictory constraints.
    if not re.fullmatch(r"[a-z0-9 .,ø-]{1,120}", head):
        raise Stopped(_UNSUPPORTED)
    if re.search(
        r"\b(?:not|never|without|blind|except|instead|avoid|ignore|no|and|or|base|plate|block|stock|disk|disc|hole|holes|pocket|pockets|pad|pads)\b",
        head,
    ):
        raise Stopped(_UNSUPPORTED)
    term = r"[a-z]{2,20}(?: [a-z]{2,20}){0,2}"
    for pattern, kinds in (
        (_RECT, ("Raised pad", "Pocket")),
        (_RECESS, ("Pocket",)),
        (_DIAMETER, ("Through hole",)),
    ):
        m = _sized(head, term, pattern)
        if m:
            return kinds, tuple(map(float, m.groups()))
    raise Stopped(_UNSUPPORTED)


def _resolve(sentence, alternatives, decision, trace):
    if decision is None:
        raise Stopped(_UNSUPPORTED)
    if not re.fullmatch(r"[a-z0-9 ,().+=ø°-]{1,240}", sentence):
        raise Stopped(_UNSUPPORTED)
    candidates = [
        Candidate(f"C{i}", _DESCRIPTIONS[k]) for i, k in enumerate(alternatives, 1)
    ]
    choices = {c.id: kind for c, kind in zip(candidates, alternatives, strict=True)}
    candidates.append(
        Candidate("STOP", "Unclear, incomplete or none of these operations.")
    )
    record = {"clause": len(trace.layouts) + 2, "accepted": False}
    trace.decisions.append(record)
    start = now()
    try:
        answer = decision.choose(sentence, candidates)
    finally:
        record["elapsed_ms"] = round(now() - start, 3)
    if (
        answer.id not in choices
        or isinstance(answer.confidence, bool)
        or not isinstance(answer.confidence, (int, float))
        or not 0.8 <= answer.confidence <= 1
    ):
        raise Stopped("No confident interpretation.")
    kind = choices[answer.id]
    record.update(accepted=True, kind=kind, confidence=answer.confidence)
    return kind


def plan(
    instruction: str, existing: Feature | None = None, *, decision=None, trace=None
) -> list[Feature]:
    """Resolve the entire part before applying even the first UI edit."""
    if trace is None:
        trace = PlanningTrace()
    clauses = iter(_clauses(instruction))
    _, verb, body = next(clauses)
    stock = [_base(verb, body, existing)]
    trace.local_clauses += 1
    for sentence, verb, body in clauses:
        head, where, count = _split_edit(body)
        local = _interpret(head)
        start = now()
        layout = placement(where, count, stock)
        if verb in ("keep", "retain", "use", "start with"):
            raise Stopped("Expected an edit after the starting solid.")
        if local:
            kind, size = local
            if (kind == "Raised pad" and verb in ("cut", "drill", "bore", "carve")) or (
                kind == "Pocket" and verb in ("drill", "bore")
            ):
                raise Stopped("Conflicting operation.")
            items = solve(stock, kind, size, layout)
            trace.local_clauses += 1
        else:
            kinds, size = _options(head)
            options = {}
            for candidate in kinds:
                if (candidate == "Raised pad" and verb in ("cut", "carve")) or (
                    verb in ("drill", "bore") and candidate != "Through hole"
                ):
                    continue
                try:
                    options[candidate] = solve(stock, candidate, size, layout)
                except Stopped:
                    continue
            if not options:
                raise Stopped("No feasible interpretation.")
        trace.solve_ms += now() - start
        if not local:
            kind = _resolve(sentence, options, decision, trace)
            items = options[kind]
        trace.layouts.append(
            dict(
                feature=kind,
                **asdict(layout),
                via="local" if local else "decision",
            )
        )
        stock.extend(items)
    actions = stock[int(existing is not None) :]
    if not actions:
        raise Stopped("Expected a nonempty edit.")
    return actions
