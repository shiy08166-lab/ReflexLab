# Finder drag stability after window checks

SwiftUI and Codex MCP each completed **10 of 10** submissions on revision `1875a80`. Both finished every file order that had failed in the [earlier ten rounds](drag-stability.md#ten-rounds). Skydive also completed 10 of 10 in that earlier experiment. We reused its recorded results and made no new Skydive submissions.

## Completion and latency

| Client and session | Completed | Steps | Mean step (ms) | P95 step (ms) | Mean task (ms) | Median task (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI · current | 10/10 | 30 | 1,471.409 | 1,563.070 | 4,414.226 | 4,428.374 |
| Codex MCP · current | 10/10 | 30 | 1,476.095 | 1,548.672 | 4,428.286 | 4,427.796 |
| SwiftUI · earlier | 8/10 | 24 | 1,651.790 | 1,717.276 | 4,955.369 | 4,971.7255 |
| Codex MCP · earlier | 8/10 | 24 | 1,648.290 | 1,730.084 | 4,944.870 | 4,966.359 |
| Skydive · earlier | 10/10 | 30 | 2,894.395 | 6,909.295 | 8,683.185 | 7,386.7655 |

All submissions count for completion. Latencies use each client's completed tasks. With 30 steps, nearest-rank P95 is the 29th sorted value. With 24 it is the 23rd. The [README chart](../README.md#benchmark-results) restricts timing to rounds completed by every participating client in that experiment. That leaves ten current pairs and seven earlier three-way groups.

Mean task time was **49.2% shorter for SwiftUI** and **49.0% shorter for MCP** than the historical Skydive mean. On just the eight rounds each entry point finished in both sessions, SwiftUI fell from 4.96 to 4.42 s and MCP from 4.94 to 4.43 s. SwiftUI finished first in seven of the ten new pairs, but the mean difference was only 14 ms. Both clients had a median near 4.43 s. The ten rounds reuse three prompts on one Mac. Session, order and desktop conditions can affect the comparison.

## Full task times

| Round | First file | SwiftUI (ms) | Codex MCP (ms) | Skydive, earlier session (ms) |
| ---: | --- | ---: | ---: | ---: |
| 1 | Ocean.txt | 4,263.748 | 4,447.057 | 6,132.493 |
| 2 | Pine.txt | 4,462.239 | 4,395.797 | 17,806.854 |
| 3 | Coral.txt | 4,398.858 | 4,400.750 | 5,940.383 |
| 4 | Pine.txt | 4,419.779 | 4,437.461 | 6,819.322 |
| 5 | Coral.txt | 4,412.300 | 4,415.303 | 7,954.209 |
| 6 | Ocean.txt | 4,435.933 | 4,467.510 | 10,071.892 |
| 7 | Coral.txt | 4,451.353 | 4,399.221 | 6,147.786 |
| 8 | Ocean.txt | 4,423.664 | 4,442.270 | 8,663.053 |
| 9 | Pine.txt | 4,433.084 | 4,418.131 | 10,756.983 |
| 10 | Ocean.txt | 4,441.302 | 4,459.361 | 6,538.880 |

## What changed

The shared worker checks the exact Finder window and file twice, verifies the TextEdit area and checks the route before pressing. It requests focus only when needed. During a drag it checks each point and releases once on interruption. A focus change to the prepared TextEdit window is accepted only at the verified endpoint. A confirmed drop remains recorded if a window subsequently covers it. The next drag requires fresh checks.

Across 60 steps, the worker requested a window raise 10 times in SwiftUI and 0 times in MCP. No approach needed a second attempt. The independent mouse observer saw 60 cross-window drags, one per inserted path. The source files remained intact. Readiness averaged 88.8 ms in SwiftUI and 78.8 ms in MCP. Visible pointer movement alone averaged 1.21 s and 1.22 s respectively. **None of the 60 full steps met 178 ms.**

A separate check placed a temporary window over the drop area with Finder out of focus. The worker verified the route after the cover disappeared, without pressing the mouse. That check is outside the twenty submissions. Automated tests cover persistent obstructions, manual takeover and interruptions while holding the button.

## Protocol and reproduction

We kept the [same instructions and ordered-path scoring](ordered-drag.md), file orders, normal pointer speed and prepared Finder and TextEdit windows. Each round ran SwiftUI first, then MCP, with fresh sample files. Both used the same Chinese instruction for that round. Starting with Ocean means Ocean → Pine → Coral. Pine and Coral rotate that order. Every filename ends in `.txt`.

Timing starts at **Run** or direct invocation of `reflexlab_drag` through the Codex app server. The first step ends when the first correct path appears and survives any corrections. Each next step runs from the preceding verified path to the next. A separate observer reads TextEdit about every 10 ms plus system overhead. All three full paths must appear exactly once in order within 75 s. Separators and header placement are ignored. Corrections during one submission count toward time. The final sequence must hold for one second, which is excluded from the timer. Setup, instruction entry, cleanup and Codex model deliberation are outside the measurement.

For a manual run, [prepare a scratch workspace](desktop.md#drag-files-from-finder-into-textedit). To check these summaries offline, run the two commands separately from the repository root. The first requires both ReflexLab entries per round. The second requires all three clients.

~~~sh
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-focus.csv
python3 -m scripts.summarize_drag docs/data/desktop-drag-stability.csv
~~~

[Twenty new observations](data/desktop-drag-focus.csv) · [Earlier three-client observations](data/desktop-drag-stability.csv) · [Scoring code](../scripts/ordered_drag.py)
