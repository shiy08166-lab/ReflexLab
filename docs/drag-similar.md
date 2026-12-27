# Similar filenames on Rapid

**Codex MCP and Skydive both finished 10/10. Only MCP met all three targets.** SwiftUI met both latency targets and finished nine of ten tasks. We kept the [Rapid build from #99](drag-first.md) and repeated the [three harder file orders](drag-stability.md) on one Mac. Each task moved three files from Finder into TextEdit.

## Results

Times are in milliseconds. Completion counts every submission. The timing columns use all completed tasks for each client. SwiftUI and Codex MCP alternated for ten rounds. Skydive then ran the same ten instructions in the same order in a separate session.

| Client | Completed | Steps ≤ 178 ms | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 9/10 | 27/27 | 128.255 | 171.761 | 384.764 | 371.300 |
| Codex MCP | 10/10 | 30/30 | 127.697 | 170.615 | 383.091 | 383.6105 |
| Skydive · later session | 10/10 | 0/30 | 3,143.397 | 6,732.179 | 9,430.190 | 8,619.682 |

**SwiftUI paused before the first drop in round 2.** The receipt reported `takeover` after 69.670 ms of observation. The trigger is unknown. There were no cross-window drags or document edits. That attempt counts as incomplete and contributes no step or task time. We checked the samples and continued with submission 4, keeping the first three records intact. No submission was retried.

The [README chart](../README.md#benchmark-results) compares the nine rounds all three clients completed. On those pairs, SwiftUI averaged 128.255 ms per step and 384.764 ms per task. MCP averaged 129.497 ms per step and 388.492 ms per task. Skydive averaged 3,137.198 ms per step and 9,411.595 ms per task. SwiftUI finished first in five pairs and MCP in four. The slight lead between SwiftUI and MCP changes with the sample. The observer reads about every 10 ms plus system overhead, so these small differences give little evidence of a speed advantage.

## The three cases

Each round used fresh files. The clients received identical Chinese instructions specifying the following order.

| Case | First | Second | Third |
| --- | --- | --- | --- |
| Digits | `Report-102.txt` | `Report-021.txt` | `Report-012.txt` |
| Separators | `Draft-01_A.txt` | `Draft-01-A.txt` | `Draft_01-A.txt` |
| Versions | `Invoice-2026-v11.txt` | `Invoice-2026-v01.txt` | `Invoice-2026-v10.txt` |

### Full task times by round

Match by round, instruction and file order. Each row pairs the SwiftUI and MCP submissions with a later Skydive submission. The [CSV](data/desktop-drag-similar.csv) preserves the actual submission sequence, with Skydive at positions 21–30.

| Round | Case | SwiftUI | Codex MCP | Skydive · later session |
| ---: | --- | ---: | ---: | ---: |
| 1 | Digits | 366.361 | 380.866 | 9,550.566 |
| 2 | Separators | Paused | 334.481 | 9,597.550 |
| 3 | Versions | 417.121 | 368.241 | 7,379.414 |
| 4 | Digits | 408.621 | 400.883 | 7,097.252 |
| 5 | Separators | 404.760 | 399.881 | 8,711.191 |
| 6 | Versions | 361.875 | 418.616 | 6,138.296 |
| 7 | Digits | 401.988 | 373.706 | 7,787.705 |
| 8 | Separators | 363.124 | 374.398 | 10,273.489 |
| 9 | Versions | 371.300 | 386.355 | 8,528.173 |
| 10 | Digits | 367.730 | 393.481 | 19,238.268 |

MCP finished faster on all ten corresponding tasks. The ratio of mean task durations was **24.62×** (Skydive divided by MCP). SwiftUI finished faster on its nine completed pairs. The ratio on those pairs was **24.46×**, conditional on completion.

**Skydive round 10** had four observed cross-window drags and three correct document edits. The first drag ended around 7.232 s and the first visible path appeared at 12.376 s. The trace cannot establish why. All elapsed time counts. This final round brought the mean Skydive task time from 8.340 s over the first nine to 9.430 s overall. Full-step P95 rose from 6,420.803 to 6,732.179 ms.

The three [earlier Skydive observations](data/desktop-drag-challenge.csv) averaged 8,315.367 ms per task. The first cycle of the new Skydive session averaged 8,842.510 ms on those same three cases. The current results use only the ten new Skydive submissions.

These are separate sessions with prepared windows, a fixed local parser and a small set of known tasks. These ratios apply only to the paired tasks above. They cannot predict general computer-use performance or long-run reliability.

### Repeated cases

| Case | SwiftUI completed | Mean task | MCP completed | Mean task | Skydive completed | Mean task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Digits | 4/4 | 386.175 | 4/4 | 387.234 | 4/4 | 10,918.448 |
| Separators | 2/3 | 383.942 | 3/3 | 369.587 | 3/3 | 9,527.410 |
| Versions | 3/3 | 383.432 | 3/3 | 391.071 | 3/3 | 7,348.628 |

The two later SwiftUI separator attempts both finished. The longest ReflexLab full step was the first SwiftUI drop in round 3 at 177.196 ms. MCP's longest step took 171.602 ms in round 1. All 57 ReflexLab drags produced the requested paths in order. Skydive recorded 31 drags for 30 paths. The original sample files stayed intact.

## Timing and scoring

- We used the same signed test bundle and Rapid speed as the distinct-name run. Both ReflexLab clients used the native pointer. Skydive used its usual controls. We ran no warmup submissions.
- The clock starts at SwiftUI Run, direct Codex app-server invocation of `reflexlab_drag`, or Return in Skydive. An independent Accessibility observer reads TextEdit. Each step ends when the next correct path first appears and survives in the final sequence. The first includes submission. Later steps include returning to Finder.
- The three full paths must appear exactly once in order within 75 seconds. Heading position and separators can vary. Any corrections within a submission count toward elapsed time. The final one-second stability check, workspace setup, input staging, cleanup and Codex model deliberation are excluded.
- The per-client target requires ten first-submission completions and both mean and nearest-rank P95 at or below 178 ms across 30 steps. P95 here uses ranks 26 of 27 for SwiftUI, 29 of 30 for both MCP and Skydive. Three-decimal reporting preserves the CSV values. Observer resolution is coarser.

### Time outside the scored interval

These are averages over completed submissions, in seconds. The harness creates fresh sample files, arranges the windows and stages the instruction before starting the clock. These steps include deliberate pauses.

| Client | Prepare windows and files | Stage input | Scored task | Combined |
| --- | ---: | ---: | ---: | ---: |
| SwiftUI | 5.477 | 1.555 | 0.385 | 7.417 |
| Codex MCP | 5.911 | 0.262 | 0.383 | 6.556 |
| Skydive | 1.685 | 4.069 | 9.430 | 15.184 |

Including the two preparation phases changes the Skydive-to-MCP ratio to about **2.32×**. These setup costs depend on the test harness. Both comparisons exclude cleanup and the final stability check. The CSV covers only the scored interval. The local JSON records the additional phases.

## How the other Skydive rows were sourced

Rapid startup, Rapid and Window checks use a different set of names (Ocean, Pine and Coral). For those three experiments, the chart joins the same ten [historical Skydive rows](data/desktop-drag-stability.csv) by round and file order. All three schedules match the earlier instructions, deadline and scoring rules. There are ten unique historical observations across those sections. The original three-client chart row uses the seven rounds all clients completed at that time.

## Recalculate

With Python 3.11 or newer, run these commands from the repository root. They read [the 30 current submissions](data/desktop-drag-similar.csv) and [the original three-case experiment](data/desktop-drag-challenge.csv) offline.

```sh
python3 -m scripts.summarize_drag docs/data/desktop-drag-similar.csv
python3 -m scripts.summarize_drag docs/data/desktop-drag-challenge.csv
python3 -m scripts.drag_challenge
```

Use `all_verified` for the first table and `matched` for the chart. The last command prints the original instructions, file creation orders and historical settings. To repeat the new schedule, [prepare the sample workspace](desktop.md#drag-files-from-finder-into-textedit) with `rapid` in place of `normal` for ReflexLab. Cycle the three cases three times, then finish with digits. Run SwiftUI followed by MCP for each pair, then run Skydive separately in the same case order. Raw JSON stays local.
