"""Conservative local shape cues and a short-lived, per-chooser decision cache."""

from collections import OrderedDict
from functools import lru_cache
import hashlib
from importlib.resources import files
import json
from threading import Lock
from time import monotonic

from .models import Stopped


@lru_cache(maxsize=1)
def _classes():
    data = files("reflexlab").joinpath("shape_terms.json").read_text(encoding="utf-8")
    return {k: frozenset(v) for k, v in json.loads(data)["groups"].items()}


# These terms imply profiles or operations the axis-aligned editor cannot
# express. A broad dictionary relation alone is insufficient evidence.
_UNSUPPORTED = frozenset(
    "dome bowl cup camber cone taper peak tip point blade knife bell grille "
    "lattice slit thread tapped threaded skew beveled countersink countersunk "
    "chamfer fillet stepped curved arched tilted conical triangular oval".split()
)
_ROLES = {"concave": "Pocket", "convex": "Raised pad", "opening": "Through hole"}


def semantic_kind(verb, term, frame, size, count):
    """Agree on shape, dimensional role, polarity and operation or abstain."""
    words = term.split()
    noun = words.pop()
    modifiers = tuple(words)
    if any(w in _UNSUPPORTED for w in (*words, noun.removesuffix("s"))):
        raise Stopped("Unsupported profile.")
    # Singular/plural forms in the index are complete words, never substrings.
    forms = {noun}
    if count > 1:
        forms.add(noun.removesuffix("s"))
        if noun.endswith("ies"):
            forms.add(noun[:-3] + "y")
    senses = {k for k, v in _classes().items() if forms & v}
    if len(senses) != 1:
        return None
    sense = senses.pop()
    if sense == "opening":
        if frame != "diameter" or verb not in ("drill", "bore"):
            return None
        if modifiers not in (
            ("through",),
            ("thru",),
            ("circular", "through"),
            ("round", "through"),
        ):
            return None
    else:
        if modifiers not in (("rectangular",), ("square",)):
            return None
        if frame == "diameter" or modifiers == ("square",) and size[0] != size[1]:
            raise Stopped("Conflicting feature dimensions.")
        if sense == "concave":
            if verb in ("drill", "bore") or (verb == "add" and frame != "depth"):
                raise Stopped("Conflicting feature direction.")
            if verb not in ("cut", "carve") and not (
                frame == "depth"
                and verb in ("machine", "mill", "make", "create", "form", "place")
            ):
                return None
        else:
            if frame == "depth" or verb in ("cut", "carve", "drill", "bore"):
                raise Stopped("Conflicting feature direction.")
            if verb not in ("add", "place", "put", "arrange"):
                return None
    return _ROLES[sense]


class DecisionCache:
    """Only a local choice label is reused. Geometry is always solved anew."""

    def __init__(self, capacity=128, ttl=300, *, clock=monotonic):
        if capacity < 1 or ttl <= 0:
            raise ValueError("Expected positive capacity and lifetime")
        self._capacity = capacity
        self._ttl = ttl
        self._clock = clock
        self._lock = Lock()
        self._items = OrderedDict()

    @staticmethod
    def key(model, instruction, candidates):
        # Include the exact normalized clause, candidate order and meanings.
        # The non-persistent cache never stores prompt text, coordinates or keys.
        payload = json.dumps(
            [model, instruction, [(c.id, c.label) for c in candidates]]
        )
        return hashlib.sha256(payload.encode()).digest()

    def get(self, key):
        with self._lock:
            pair = self._items.pop(key, None)
            if pair is None or pair[0] <= self._clock():
                return None
            self._items[key] = pair
            return pair[1]

    def put(self, key, kind):
        if kind not in _ROLES.values():
            raise ValueError("Invalid cached feature")
        with self._lock:
            self._items[key] = (self._clock() + self._ttl, kind)
            self._items.move_to_end(key)
            if len(self._items) > self._capacity:
                self._items.popitem(last=False)

    def clear(self):
        with self._lock:
            self._items.clear()
