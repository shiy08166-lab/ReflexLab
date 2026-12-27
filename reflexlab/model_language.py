"""Compose bounded English modeling instructions into validated geometric edits.

Local interpretation always runs first. The optional chooser may select an
operation for an unfamiliar term. It cannot provide code, numbers or positions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re

from .model_geometry import Feature, LIMIT, solve
from .model_layout import COUNT, N, integer, placement
from .model_semantics import DecisionCache, semantic_kind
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
    cache_hits: int = 0
    cache_misses: int = 0
    prediction: dict = field(default_factory=dict)

    def summary(self):
        return dict(
            local_clauses=self.local_clauses,
            semantic_hits=sum(x["via"] == "semantic" for x in self.layouts),
            cache_hits=self.cache_hits,
            cache_misses=self.cache_misses,
            prediction=self.prediction,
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
    term = r"(?P<term>[a-z]{2,20}(?: [a-z]{2,20}){0,2}?)"
    for pattern, kinds in (
        (_RECT, ("Raised pad", "Pocket")),
        (_RECESS, ("Pocket",)),
        (_DIAMETER, ("Through hole",)),
    ):
        m = _sized(head, term, pattern)
        if m:
            idx = m.re.groupindex["term"]
            size = tuple(float(v) for i, v in enumerate(m.groups(), 1) if i != idx)
            frame = {_RECT: "box", _RECESS: "depth", _DIAMETER: "diameter"}[pattern]
            return kinds, size, m["term"], frame
    raise Stopped(_UNSUPPORTED)


def _resolve(sentence, alternatives, decision, trace, pending):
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
    cache = getattr(decision, "cache", None)
    if isinstance(cache, DecisionCache):
        key = cache.key(decision.model, sentence, candidates)
        cached = cache.get(key)
        if cached in alternatives:
            trace.cache_hits += 1
            return cached, "cache"
        trace.cache_misses += 1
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
    if isinstance(cache, DecisionCache) and answer.confidence >= 0.9:
        pending.append((cache, key, kind))
    return kind, "decision"


@dataclass(frozen=True)
class Edit:
    sentence: str
    verb: str
    where: str
    count: int
    size: tuple[float, ...]
    kinds: tuple[str, ...]
    via: str


def prepare(instruction: str):
    """Predict feature types for every clause without a browser, API or stock."""
    clauses = iter(_clauses(instruction))
    _, base_verb, base_body = next(clauses)
    edits = []
    for sentence, verb, body in clauses:
        if verb in ("keep", "retain", "use", "start with"):
            raise Stopped("Expected an edit after the starting solid.")
        head, where, count = _split_edit(body)
        literal = _interpret(head)
        if literal:
            kind, size = literal
            kinds = (kind,)
            via = "local"
        else:
            kinds, size, term, frame = _options(head)
            hint = semantic_kind(verb, term, frame, size, count)
            if hint and hint not in kinds:
                raise Stopped("Conflicting semantic and dimensional cues.")
            if hint:
                kinds = (hint,)
            via = "semantic" if hint else "unresolved"
        edits.append(Edit(sentence, verb, where, count, size, kinds, via))
    return (base_verb, base_body), tuple(edits)


def complete(prepared, existing, decision, trace):
    """Resolve geometry against observed stock before accepting any choice."""
    (verb, body), edits = prepared
    stock = [_base(verb, body, existing)]
    trace.local_clauses += 1
    pending = []
    for edit in edits:
        start = now()
        layout = placement(edit.where, edit.count, stock)
        options = {}
        for kind in edit.kinds:
            if (kind == "Raised pad" and edit.verb in ("cut", "carve")) or (
                edit.verb in ("drill", "bore") and kind != "Through hole"
            ):
                continue
            try:
                options[kind] = solve(stock, kind, edit.size, layout)
            except Stopped:
                if edit.via != "unresolved":
                    raise
        if not options:
            raise Stopped("No feasible interpretation.")
        trace.solve_ms += now() - start
        via = edit.via
        if via == "unresolved":
            kind, via = _resolve(edit.sentence, options, decision, trace, pending)
        else:
            kind = edit.kinds[0]
            trace.local_clauses += 1
        trace.layouts.append(dict(feature=kind, **asdict(layout), via=via))
        stock.extend(options[kind])
    actions = stock[int(existing is not None) :]
    if not actions:
        raise Stopped("Expected a nonempty edit.")
    # Discard tentative choices if a later constraint invalidates the plan.
    for cache, key, kind in pending:
        cache.put(key, kind)
    return actions


def plan(
    instruction: str, existing: Feature | None = None, *, decision=None, trace=None
) -> list[Feature]:
    """Resolve the entire part before applying even the first UI edit."""
    if trace is None:
        trace = PlanningTrace()
    return complete(prepare(instruction), existing, decision, trace)
