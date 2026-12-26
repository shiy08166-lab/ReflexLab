"""Score a sequence of complete sample paths in a disposable TextEdit document."""

import re


class OrderedDrag:
    """Track surviving prefixes without counting removed paths or replaying input."""

    def __init__(self, paths):
        self.paths = tuple(paths)
        if len(set(self.paths)) != 3 or any(not p.startswith("/") for p in self.paths):
            raise ValueError("Expected three distinct absolute paths")
        self.pattern = re.compile("|".join(map(re.escape, self.paths)))
        self.offsets = []
        self.last_ns = -1

    def indices(self, text):
        """Ignore the fixture heading and separators. Never match just a basename."""
        # Some versions of TextEdit insert paths directly beside the heading or
        # one another. Remove the heading only at a boundary between tokens.
        value = text.replace("Drop list", "\n", 1)
        found = []
        cursor = 0
        for match in self.pattern.finditer(value):
            gap = value[cursor : match.start()]
            if gap.endswith("file://"):
                gap = gap[:-7]
            if gap.strip(" \t\r\n,;，、；\"'()[]<>"):
                return None
            found.append(self.paths.index(match[0]))
            cursor = match.end()
        if value[cursor:].strip(" \t\r\n,;，、；\"'()[]<>"):
            return None
        return found

    def observe(self, text, elapsed_ns):
        """Return true only for the requested full sequence in its current state."""
        if elapsed_ns <= self.last_ns:
            raise ValueError("Timestamps must increase")
        self.last_ns = elapsed_ns
        order = self.indices(text)
        if order is None:
            self.offsets.clear()
            return False
        prefix = 0
        for i, actual in enumerate(order):
            if i != actual:
                break
            prefix += 1
        if prefix == 3 and len(order) != 3:
            # Removing an extra drop is part of the time to complete step three.
            prefix = 2
        del self.offsets[prefix:]
        self.offsets.extend([elapsed_ns] * (prefix - len(self.offsets)))
        return prefix == 3

    def events(self):
        """Grouped arrivals have no independently observable per-step duration."""
        result = []
        previous = 0
        for i, stamp in enumerate(self.offsets):
            grouped = self.offsets.count(stamp) > 1
            result.append(
                dict(
                    index=i + 1,
                    name=self.paths[i].rsplit("/", 1)[-1],
                    offset_ns=stamp,
                    step_ms=None if grouped else round((stamp - previous) / 1e6, 3),
                    elapsed_ms=round(stamp / 1e6, 3),
                )
            )
            previous = stamp
        return result
