# Rapid Finder drags

**Both clients completed 10/10 tasks on their first submission. Both met the 178 ms mean target and missed it at P95.** Each client had two slow first drops. They split the ten rounds evenly on task time, with a difference of only 5.502 ms between the means.

## Completion and latency

All times are in milliseconds. Each row covers ten completed tasks and 30 separately observed steps.

| Client and session | Completed | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI · Rapid | 10/10 | 133.992 | 182.357 | 401.977 | 399.5195 |
| Codex MCP · Rapid | 10/10 | 132.158 | 191.289 | 396.475 | 398.6525 |
| SwiftUI · previous | 10/10 | 1,471.409 | 1,563.070 | 4,414.226 | 4,428.374 |
| Codex MCP · previous | 10/10 | 1,476.095 | 1,548.672 | 4,428.286 | 4,427.796 |
| Skydive · historical | 10/10 | 2,894.395 | 6,909.295 | 8,683.185 | 7,386.7655 |

Mean task time fell by **90.9% for SwiftUI** and **91.0% for Codex MCP** versus [normal speed with window checks](drag-focus.md). Both were faster in each of the ten corresponding rounds. We reused ten [historical Skydive tasks](drag-stability.md) on the same file orders. No new Skydive run took place. The [README chart](../README.md#benchmark-results) shows only the seven rounds all three clients completed in that historical session, so the Skydive mean there is 9.45 s.

This experiment measures a specific drag operation on one Mac with three prepared samples. The sessions ran at different times. The schedule always put SwiftUI first. The timing difference between the two clients is small relative to the variation across rounds. These data do not establish a general advantage for computer use.

## Where the time went

| Client | Mean first step | Mean second step | Mean third step | Steps ≤ 178 ms | P95 excess |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 171.679 | 120.801 | 109.496 | 28/30 | 4.357 |
| Codex MCP | 166.724 | 122.413 | 107.339 | 28/30 | 13.289 |

SwiftUI exceeded 178 ms on the first file in rounds 6 and 7 (189.495 and 182.357 ms). MCP did so in rounds 4 and 8 (191.289 and 191.926 ms). All 40 subsequent drops met the target. P95 uses rank 29 of 30 sorted full steps per client, including every first step. The observer sleeps about 10 ms between reads, plus system overhead. Small differences should be interpreted at that resolution.

The four slow first steps averaged 188.767 ms, including 86.112 ms of pointer movement. The other 16 first steps averaged 164.310 ms with 70.878 ms of movement. These timings point to the first approach and carry as candidates for further measurement. Some checks overlap movement. The diagnostic intervals cannot simply be added together.

## Task times by round

| Round | First file | Rapid SwiftUI | Rapid MCP | Previous SwiftUI | Previous MCP | Historical Skydive |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Ocean.txt | 380.977 | 382.142 | 4,263.748 | 4,447.057 | 6,132.493 |
| 2 | Pine.txt | 409.094 | 408.602 | 4,462.239 | 4,395.797 | 17,806.854 |
| 3 | Coral.txt | 381.235 | 409.793 | 4,398.858 | 4,400.750 | 5,940.383 |
| 4 | Pine.txt | 406.356 | 418.155 | 4,419.779 | 4,437.461 | 6,819.322 |
| 5 | Coral.txt | 427.464 | 399.974 | 4,412.300 | 4,415.303 | 7,954.209 |
| 6 | Ocean.txt | 420.688 | 378.391 | 4,435.933 | 4,467.510 | 10,071.892 |
| 7 | Coral.txt | 425.316 | 384.909 | 4,451.353 | 4,399.221 | 6,147.786 |
| 8 | Ocean.txt | 385.187 | 412.699 | 4,423.664 | 4,442.270 | 8,663.053 |
| 9 | Pine.txt | 390.766 | 397.331 | 4,433.084 | 4,418.131 | 10,756.983 |
| 10 | Ocean.txt | 392.683 | 372.755 | 4,441.302 | 4,459.361 | 6,538.880 |

Orders rotate through Ocean → Pine → Coral, Pine → Coral → Ocean and Coral → Ocean → Pine. Each sample ends in `.txt`. The timer starts before **Run** or direct invocation of `reflexlab_drag` through the Codex app server. In the Skydive session it started before Return. The first step includes submission and the wait for the first surviving path. Subsequent steps include returning to Finder and waiting for each next path. Task time ends at the first observation of the final correct sequence that stays correct for a second. The one-second confirmation hold, fixture setup, instruction staging, cleanup and any Codex model turn are excluded.

The test harness spent an additional 5.92 s on average preparing each SwiftUI workspace and 5.96 s for MCP. Staging took another 1.55 s and 0.26 s respectively. Including these phases gives **7.87 s and 6.61 s** on average. Those figures include deliberate harness waits and are separate from the submission-to-result measurements.

## What changed

Rapid on revision `7aa4432` shortens the route to a checked point inside TextEdit. The pointer moves a short distance within Finder to begin the drag and makes a final movement inside the text area before release. The average straight-line carry was about 578 screen points. Mean movement per step fell from 1,209.6 to 58.1 ms in SwiftUI and from 1,216.0 to 57.1 ms in MCP. A file watcher wakes the prepared worker when the local grant is consumed. The worker overlaps read-only checks with input listener setup and the unpressed approach. It checks the route before pressing and each actual point during the drag. An interruption after pressing releases the button once and stops the task.

The [previous build](drag-focus.md) used normal speed on revision `1875a80`. The new SwiftUI panel stayed visible to one side during preparation instead of reopening over the workspace. This reduced focus changes. The experiment changed several things together, so it cannot isolate the effect of speed alone. No formal attempt requested a window raise, retried an approach or lost an input event monitor. The observer recorded 60 separate drags and 60 ordered insertions. All source files remained unchanged.

## Protocol and reproduction

We fixed the build and the 20 submissions before scoring. Each pair ran SwiftUI then Codex MCP with fresh samples, the same Chinese instruction and the same Finder and TextEdit window sizes as before. The [ordered-path rule](ordered-drag.md) requires all three full paths exactly once in order within 75 seconds. It allows separators, changes in header placement and corrections within the submission. All waiting and corrections count. No completed trial was replaced. Development runs were separate and included pauses and a missed drop on earlier builds.

To try it manually, [prepare a sample workspace](desktop.md#drag-files-from-finder-into-textedit) and choose Rapid. To check the published observations offline with Python 3.11 or later, run these commands from the repository root.

~~~sh
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-speed.csv
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-focus.csv
python3 -m scripts.summarize_drag docs/data/desktop-drag-stability.csv
~~~

Use `all_verified` for the five rows in the first table. The public CSVs contain anonymous timings. Raw local records stay on the test machine.

[Rapid CSV](data/desktop-drag-speed.csv) · [Previous CSV](data/desktop-drag-focus.csv) · [Historical CSV](data/desktop-drag-stability.csv) · [Scoring code](../scripts/ordered_drag.py)
