# Finder to TextEdit with corrections

See [ten more rounds](drag-stability.md) for the separate stability run with the same instructions and scoring.

All three clients finished **3 of 3** tasks on revision `c21c009`. SwiftUI finished first in every file order. This run used the [same three Chinese instructions](benchmark.md#nine-first-attempts), client rotation and window sizes as the [strict comparison](benchmark.md#drag-comparison-after-the-fix). Only the external scoring and observation rules changed. The two rounds use separate samples.

## What counted

One submission had up to 75 seconds to place all three absolute sample paths in TextEdit, exactly once each, in order. We ignored the heading, line breaks and separators. A wrong edit no longer ended the attempt. Each client could correct it on its own clock. No operator intervened, resubmitted a goal or reset the timer.

The prompt still asked for individual mouse drags to the end of the document. This test measures the resulting path sequence. It does not require exact placement relative to the heading or prove how every edit was made. The observer saw 27 cross-window drags, three per attempt. All original files were intact.

## Results

Each client contributed nine full steps. All times are in milliseconds.

| Client | Tasks | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 3/3 | 1,618.708 | 1,736.057 | 4,856.123 | 4,928.435 |
| ReflexLab Codex MCP | 3/3 | 1,653.753 | 1,736.786 | 4,961.259 | 4,964.457 |
| Skydive | 3/3 | 6,095.044 | 33,909.905 | 18,285.133 | 7,909.371 |

| Run | First file | Client | Step 1 | Step 2 | Step 3 | Full task |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | Ocean | SwiftUI | 1,467.766 | 1,594.896 | 1,621.536 | 4,684.198 |
| 2 | Ocean | Skydive | 33,909.905 | 2,471.179 | 2,743.294 | 39,124.379 |
| 3 | Ocean | Codex MCP | 1,732.363 | 1,611.973 | 1,620.120 | 4,964.457 |
| 4 | Pine | Skydive | 5,045.174 | 1,251.254 | 1,612.943 | 7,909.371 |
| 5 | Pine | Codex MCP | 1,714.830 | 1,630.655 | 1,607.905 | 4,953.390 |
| 6 | Pine | SwiftUI | 1,697.198 | 1,623.413 | 1,607.823 | 4,928.435 |
| 7 | Coral | Codex MCP | 1,736.786 | 1,610.681 | 1,618.462 | 4,965.929 |
| 8 | Coral | SwiftUI | 1,736.057 | 1,609.889 | 1,609.791 | 4,955.736 |
| 9 | Coral | Skydive | 3,675.998 | 2,521.191 | 1,624.460 | 7,821.649 |

### Why the timing spread matters

In run 2 the first edit arrived at 5.762 s. The path was inserted inside the heading, leaving a trailing letter attached to the filename. The observer accepted a complete first path at 33.910 s. The remaining two drops took 5.214 s combined. The full task took 39.124 s and heavily influenced the mean and P95. The timestamps cannot separate model time from other delays.

All three Skydive documents ended with the paths before the heading's line break. All six ReflexLab documents had the paths after it. Both layouts satisfied the new rule. This result illustrates how much the scoring contract can affect reported success.

### Timing and scope

- Use fresh disposable samples and already open windows on one Mac. Start before SwiftUI Run, direct invocation of the Codex MCP tool, or Return in Skydive. Exclude prompt staging, window preparation, Codex model deliberation, closing narration and cleanup.
- Read the accessibility value with a 10 ms sleep between checks. Time a step from submission or the previous retained path to the next verified path. Invalidate timestamps for any paths removed during correction. The final sequence must hold for one second. Stop the clock at its first appearance, excluding that confirmation interval.
- Retain corrections in the elapsed time. If a single observation introduces multiple paths, their individual times are unknown. Every step in this run was separately visible. Small rounding differences can occur between task totals and the sum of step times.
- P95 uses nearest rank and equals the observed maximum here. No step met 178 ms. These three orders cannot establish reliability on arbitrary desktop tasks.

## Reproduce the summary

Run from the repository root with Python 3.11 or later.

~~~sh
python3 scripts/summarize_drag.py docs/data/desktop-drag-ordered.csv
python3 -m unittest discover -s tests -p test_ordered_drag.py
python3 -m scripts.benchmark_table
~~~

The [anonymous CSV](data/desktop-drag-ordered.csv) contains every attempt. The [path observer](../scripts/ordered_drag.py) and [tests](../tests/test_ordered_drag.py) show how the scoring handles wrong paths, edits and timing. The README includes the strict and ordered-path results separately.
