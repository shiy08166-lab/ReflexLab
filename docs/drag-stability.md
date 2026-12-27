# Finder drag stability and similar filenames

Two experiments on one Mac used revision `5bae328` and the [ordered-path rule](ordered-drag.md). The first repeated three familiar file orders across ten rounds. The second used three new sets of filenames. Each client received exactly one submission per round, and each set of three clients used the same instruction. We keep the two experiments separate.

## Ten rounds

SwiftUI **8/10**, Codex MCP **8/10**, Skydive **10/10**. Both ReflexLab entry points were faster than Skydive in each of the 7 rounds that all three finished. Skydive completed more tasks. A fast stop would distort latency measurements, so the timing columns below use only completed tasks for each client.

| Client | Success | Steps | Mean step (ms) | P95 step (ms) | Mean task (ms) | Median task (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 8/10 | 24 | 1,651.790 | 1,717.276 | 4,955.369 | 4,971.725 |
| ReflexLab Codex MCP | 8/10 | 24 | 1,648.290 | 1,730.084 | 4,944.870 | 4,966.359 |
| Skydive | 10/10 | 30 | 2,894.395 | 6,909.295 | 8,683.185 | 7,386.765 |

### Compare the same rounds

The [README table](../README.md#benchmark-results) uses the intersection of completed rounds for timing. All submissions still count toward success rates. SwiftUI finished first four times and MCP three times. Their matched mean task times differed by less than 15 ms.

| Client | Success | Steps | Mean step (ms) | P95 step (ms) | Mean task (ms) | Median task (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 8/10 | 21 | 1,652.778 | 1,717.276 | 4,958.335 | 4,978.105 |
| ReflexLab Codex MCP | 8/10 | 21 | 1,657.576 | 1,730.084 | 4,972.726 | 4,976.806 |
| Skydive | 10/10 | 21 | 3,148.473 | 6,909.295 | 9,445.420 | 8,663.053 |

### All submissions

| Round | First file | SwiftUI (ms) | Codex MCP (ms) | Skydive (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | Ocean.txt | 4,808.047 | 4,954.209 | 6,132.493 |
| 2 | Pine.txt | 4,965.346 | 4,976.806 | 17,806.854 |
| 3 | Coral.txt | — | — | 5,940.383 |
| 4 | Pine.txt | — | 4,749.873 | 6,819.322 |
| 5 | Coral.txt | 4,934.604 | — | 7,954.209 |
| 6 | Ocean.txt | 4,978.105 | 4,955.912 | 10,071.892 |
| 7 | Coral.txt | 5,021.654 | 4,940.902 | 6,147.786 |
| 8 | Ocean.txt | 4,978.875 | 4,978.244 | 8,663.053 |
| 9 | Pine.txt | 4,991.378 | 5,000.673 | 10,756.983 |
| 10 | Ocean.txt | 4,964.942 | 5,002.338 | 6,538.880 |

A dash marks a failed task. The [timing rows](data/desktop-drag-stability.csv) retain verified intermediate steps and the time until each stop. Four failures occurred in three rounds.

| Round | Client | Stopped after (ms) | Observation |
| ---: | --- | ---: | --- |
| 3 | Codex MCP | 3,201.692 | Interrupted after pressing. Two paths were already correct. |
| 3 | SwiftUI | 247.242 | The drop area was covered. |
| 4 | SwiftUI | 328.894 | The task window was outside the foreground. |
| 5 | Codex MCP | 1,526.105 | Could not activate the prepared window after the first path. |

The ten rounds ran in two sessions. The first three were retained byte for byte when we resumed at round four. One window setup before the ninth submission stopped before the instruction was sent. The replacement setup was the only submission for that slot. We kept all four failed submissions. These records describe interruptions and window checks. They cannot attribute every interruption to a specific process or person.

## Similar filenames

SwiftUI **3/3**, Codex MCP **3/3**, Skydive **3/3**. The creation order differed from the requested sequence in every group. The instruction followed the [original Chinese template](benchmark.md#nine-first-attempts) with only the filenames changed. The requested orders were as follows.

1. `Report-102.txt` → `Report-021.txt` → `Report-012.txt`
2. `Draft-01_A.txt` → `Draft-01-A.txt` → `Draft_01-A.txt`
3. `Invoice-2026-v11.txt` → `Invoice-2026-v01.txt` → `Invoice-2026-v10.txt`

| Client | Success | Steps | Mean step (ms) | P95 step (ms) | Mean task (ms) | Median task (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 3/3 | 9 | 1,627.156 | 1,711.906 | 4,881.469 | 4,898.698 |
| ReflexLab Codex MCP | 3/3 | 9 | 1,634.389 | 1,691.751 | 4,903.167 | 4,890.770 |
| Skydive | 3/3 | 9 | 2,771.789 | 6,186.927 | 8,315.367 | 8,031.385 |

| Round | First file | SwiftUI (ms) | Codex MCP (ms) | Skydive (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | Report-102.txt | 4,898.698 | 4,890.770 | 10,123.516 |
| 2 | Draft-01_A.txt | 4,918.589 | 4,882.483 | 8,031.385 |
| 3 | Invoice-2026-v11.txt | 4,827.119 | 4,936.247 | 6,791.201 |

See the [anonymous challenge CSV](data/desktop-drag-challenge.csv). Three rounds are a small check on filename selection. They do not measure reliability on arbitrary folders or desktop tasks.

## How the test works

- Each run uses a fresh Finder folder and a plain TextEdit document. We rotate client order across SwiftUI, Skydive and direct Codex MCP calls. Ocean, Pine and Coral lead four, three and three of the ten standard rounds respectively. All three clients occupy each starting position at least three times.
- We check for three exact paths once each in order and allow the client to correct its own mistakes within 75 seconds. The location of the header newline is irrelevant. Corrections count toward task time. We check that the final sequence holds for one second and exclude that confirmation interval.
- The timer starts at Run, direct tool invocation or Return in Skydive. A step ends when its path is confirmed. Preparation, typing the prompt, Codex model deliberation and cleanup are excluded. We pool full steps from successful tasks. Nearest-rank P95 uses rank 23 of 24 for each ReflexLab client and 29 of 30 for Skydive in the ten-round experiment.
- The same Mac, local instruction parser, normal pointer speed and prepared windows limit generalization. These results do not isolate model speed or predict long-run success. No measured full step on a completed task met 178 ms.

## Reproduce the analysis

With Python 3.11 or later, run these offline commands from the project root.

~~~sh
python3 scripts/summarize_drag.py docs/data/desktop-drag-stability.csv
python3 scripts/summarize_drag.py docs/data/desktop-drag-challenge.csv
python3 -m scripts.drag_challenge
python3 -m unittest discover -s tests -p test_drag_challenge.py
python3 -m scripts.benchmark_table
~~~

The first two commands report both `all_verified` and `matched` timings. The third prints the new filename sets, preparation arguments and exact prompts without opening apps or starting a model. For a manual trial, use the [prepared Mac workspace](desktop.md#drag-files-from-finder-into-textedit). Create a fresh workspace with each case's `prepare` arguments before each client submission.

The offline observer tests exercise 81 three-file sequences across these fixtures, including repeats and incorrect order, plus wrong directories and corrections. Those checks add no live attempts to the tables.
