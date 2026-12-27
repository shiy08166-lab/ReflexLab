"""Build the README comparison from the published CSVs with Python 3.11+."""

import csv
from html import escape
from pathlib import Path

from scripts import summarize_cold, summarize_drag

DOCS = Path(__file__).resolve().parents[1] / "docs"
CHART = DOCS / "images/benchmark-results.svg"
HISTORICAL = "Skydive · historical reference"
SUPPLEMENT = "Skydive · later session"
DATASETS = (
    ("Drag · Takeover checks", "desktop-drag-takeover", HISTORICAL),
    ("Drag · Similar names, Rapid", "desktop-drag-similar", SUPPLEMENT),
    ("Drag · Rapid startup", "desktop-drag-first", HISTORICAL),
    ("Drag · Rapid", "desktop-drag-speed", HISTORICAL),
    ("Drag · Window checks", "desktop-drag-focus", HISTORICAL),
    ("Drag · Earlier ten rounds", "desktop-drag-stability", "Corrections allowed"),
    ("Drag · Similar filenames", "desktop-drag-challenge", "Three harder orders"),
    ("Drag · Original three rounds", "desktop-drag-ordered", "Corrections allowed"),
    ("Drag · Strict placement", "desktop-drag-rematch", "Stop on first error"),
    ("Cold browser · Native pointer", "catalog-pointer", "Visible clicks"),
    ("Cold browser · Adaptive waits", "catalog-readiness", "Early page checks"),
    ("Cold browser · Standard input", "cold-catalog", "Default page waits"),
)
CLIENTS = ("swift", "codex", "sky")
LABELS = (
    "Tasks completed",
    "Mean full step",
    "P95 full step",
    "Mean task",
    "Median task",
)
GROUP_HEIGHT = 48 + 46 * len(LABELS)


def load_rows(stem):
    with (DOCS / f"data/{stem}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def with_historical_skydive(rows, baseline):
    """Join one archived Skydive observation per round without changing the source CSVs."""
    summarize_drag.summarize(rows, reflexlab_only=True)
    summarize_drag.summarize(baseline)
    sky = [row for row in baseline if row["client"] == "sky"]
    expected = [row["group"] for row in sky]
    for client in summarize_drag.REFLEXLAB:
        if [r["group"] for r in rows if r["client"] == client] != expected:
            raise ValueError("Historical round or file order differs")
    # The order field is local to each CSV. Renumber only the temporary join.
    return rows + [dict(row, order=str(i)) for i, row in enumerate(sky, len(rows) + 1)]


def sections():
    for name, stem, note in DATASETS:
        drag = stem.startswith("desktop-drag-")
        rows = load_rows(stem)
        if note == HISTORICAL:
            baseline = (
                "desktop-drag-similar"
                if stem == "desktop-drag-takeover"
                else "desktop-drag-stability"
            )
            rows = with_historical_skydive(rows, load_rows(baseline))
        if drag:
            result = summarize_drag.summarize(rows)
        else:
            result = summarize_cold.summarize(rows)["primary"]
        attempts = [result["clients"][client] for client in CLIENTS]
        totals = {r["attempts"] for r in attempts}
        if len(totals) != 1:
            raise ValueError("Unequal numbers of attempts")
        total = totals.pop()
        matched = result["matched_groups"]
        values = []
        for r in attempts:
            times = r["all_verified"] if drag and not matched else r["matched"]
            step = times["full_step"]
            task = times["task" if drag else "total_ms"]
            values.append(
                (
                    r["verified"],
                    step["mean_ms"],
                    step["p95_ms"],
                    task["mean_ms"],
                    task["median_ms"],
                )
            )
        yield name, note, total, matched, list(zip(*values, strict=True))


def format_row(index, values, attempts):
    if index == 0:
        labels = [f"{x} / {attempts}" for x in values]
    elif index in (3, 4):
        labels = ["—" if x is None else f"{x / 1000:.2f} s" for x in values]
    else:
        labels = ["—" if x is None else f"{x:,.0f} ms" for x in values]
    if len(values) == 2:
        labels.append("Not run")
    if any(x is None for x in values):
        return labels, set()
    best = (max if index == 0 else min)(values)
    # A tie at the precision shown should look like a tie.
    return labels, {labels[values.index(best)]}


def text_table():
    lines = [
        "| Experiment | Metric | SwiftUI | Codex MCP | Skydive |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for name, note, total, _, rows in sections():
        for i, (metric, row) in enumerate(zip(LABELS, rows, strict=True)):
            labels, _ = format_row(i, row, total)
            if note == HISTORICAL:
                labels[2] += " (historical)"
            elif note == SUPPLEMENT:
                labels[2] += " (later session)"
            lines.append("| " + " | ".join([name, metric, *labels]) + " |")
    return "\n".join(lines)


def render():
    groups = list(sections())
    width = 1120
    bottom = 158 + GROUP_HEIGHT * len(groups)
    height = bottom + 108
    ink = "#151c27"
    muted = "#475668"
    blue = "#1966ba"
    items = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Benchmark results by client and task</title>',
        '<desc id="desc">All attempts count for completion. Timing comparisons '
        "use shared completions when available. The takeover retest reuses the "
        "ten Skydive tasks with similar names. Three distinct-name retests "
        "share a separate set of ten historical Skydive tasks. "
        "See the text table "
        "in the README for every value.</desc>",
        '<g font-family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Arial, sans-serif" '
        'style="font-variant-numeric:tabular-nums">',
    ]

    def box(x, y, w, h, color, extra=""):
        items.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"{extra}/>'
        )

    def text(x, y, label, size, weight=400, color=ink, anchor="start"):
        items.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(label)}</text>'
        )

    box(0, 0, width, height, "#ffffff")
    text(32, 51, "Benchmark results", 36, 700)
    text(1088, 48, "ReflexLab   /   macOS", 19, 600, muted, "end")
    box(400, 82, 464, 76, "#e7f2ff", ' rx="10"')
    box(400, 124, 464, 34, "#e7f2ff")
    text(32, 131, "Metric", 21, 700)
    text(632, 108, "ReflexLab", 19, 650, blue, "middle")
    for x, caption in [(516, "SwiftUI"), (748, "Codex MCP"), (980, "Skydive")]:
        text(x, 140 if x != 980 else 131, caption, 21, 700, ink, "middle")
    for idx, (name, note, total, matched, rows) in enumerate(groups):
        top = 158 + GROUP_HEIGHT * idx
        box(0, top, width, 48, "#e9eef4")
        text(32, top + 31, name, 21, 700)
        text(632, top + 31, note, 18, 500, muted, "middle")
        scope = f"{matched} of {total} matched" if matched else "No matched groups"
        text(1088, top + 31, scope, 18, 600, ink, "end")
        for i, (metric, row) in enumerate(zip(LABELS, rows, strict=True)):
            y = top + 48 + i * 46
            text(32, y + 30, metric, 20)
            labels, best = format_row(i, row, total)
            if i and not matched:
                best = set()
            for j, label in enumerate(labels):
                x = 400 + j * 232
                if label in best:
                    box(x, y, 232, 46, "#e5f1ff" if j < 2 else "#e4e7ec")
                text(
                    x + 116,
                    y + 30,
                    label,
                    20,
                    700 if label in best else 400,
                    ink,
                    "middle",
                )
            box(24, y + 45, width - 48, 1, "#d6dfe7")
    box(631, 118, 1, 40, "#c5dcf6")
    for idx in range(len(groups)):
        box(631, 206 + GROUP_HEIGHT * idx, 1, GROUP_HEIGHT - 48, "#c5dcf6")
    box(400, 82, 464, bottom - 82, "none", ' rx="10" stroke="#3885dc" stroke-width="2"')
    text(
        32,
        bottom + 39,
        "Bold marks the best comparable results, including ties. Lower times are better.",
        19,
        600,
    )
    text(
        32,
        bottom + 72,
        "Times use matched groups. Where none matched, individual finishes appear without a ranking.",
        18,
        400,
        muted,
    )
    return "\n".join([*items, "</g>", "</svg>", ""])


def update():
    readme = DOCS.parent / "README.md"
    contents = readme.read_text(encoding="utf-8")
    start = "<!-- benchmark-table:start -->"
    end = "<!-- benchmark-table:end -->"
    if contents.count(start) != 1 or contents.count(end) != 1:
        raise ValueError("Expected one benchmark table in the README")
    before, rest = contents.split(start)
    _, after = rest.split(end)
    svg = render()
    table = text_table()
    CHART.write_text(svg, encoding="utf-8")
    readme.write_text(f"{before}{start}\n\n{table}\n\n{end}{after}", encoding="utf-8")


if __name__ == "__main__":
    update()
