# Similar filenames on Rapid

**Codex MCP met all three targets. SwiftUI met both latency targets and finished nine of ten tasks.** We kept the [Rapid build from #99](drag-first.md) and repeated the [three harder file orders](drag-stability.md) on one Mac. Each task moved three files from Finder into TextEdit.

## Results

Times are in milliseconds. Completion counts every submission. The timing columns use all completed tasks for each client. Skydive ran once per case in the earlier session.

| Client | Completed | Steps ≤ 178 ms | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 9/10 | 27/27 | 128.255 | 171.761 | 384.764 | 371.300 |
| Codex MCP | 10/10 | 30/30 | 127.697 | 170.615 | 383.091 | 383.6105 |
| Skydive · historical | 3/3 | 0/9 | 2,771.789 | 6,186.927 | 8,315.367 | 8,031.385 |

**SwiftUI paused before the first drop in round 2.** The receipt reported `takeover` after 69.670 ms of observation. The trigger is unknown. There were no cross-window drags or document edits. That attempt counts as incomplete and contributes no step or task time. We checked the samples and continued with submission 4, keeping the first three records intact. No submission was retried.

The [README chart](../README.md#benchmark-results) compares the nine rounds both clients completed. On those pairs, SwiftUI averaged 128.255 ms per step and 384.764 ms per task. MCP averaged 129.497 ms per step and 388.492 ms per task. SwiftUI finished first in five pairs and MCP in four. The slight lead changes with the sample. The observer reads about every 10 ms plus system overhead, so these small differences give little evidence of a speed advantage.

## The three cases

Each round used fresh files. The clients received identical Chinese instructions specifying the following order.

| Case | First | Second | Third |
| --- | --- | --- | --- |
| Digits | `Report-102.txt` | `Report-021.txt` | `Report-012.txt` |
| Separators | `Draft-01_A.txt` | `Draft-01-A.txt` | `Draft_01-A.txt` |
| Versions | `Invoice-2026-v11.txt` | `Invoice-2026-v01.txt` | `Invoice-2026-v10.txt` |

### Full task times by round

Each row starts with SwiftUI, followed by Codex MCP. The last column aligns the three earlier Skydive observations with the first cycle only. A dash means no additional Skydive observation.

| Round | Case | SwiftUI | Codex MCP | Historical Skydive |
| ---: | --- | ---: | ---: | ---: |
| 1 | Digits | 366.361 | 380.866 | 10,123.516 |
| 2 | Separators | Paused | 334.481 | 8,031.385 |
| 3 | Versions | 417.121 | 368.241 | 6,791.201 |
| 4 | Digits | 408.621 | 400.883 | — |
| 5 | Separators | 404.760 | 399.881 | — |
| 6 | Versions | 361.875 | 418.616 | — |
| 7 | Digits | 401.988 | 373.706 | — |
| 8 | Separators | 363.124 | 374.398 | — |
| 9 | Versions | 371.300 | 386.355 | — |
| 10 | Digits | 367.730 | 393.481 | — |

In the first cycle, MCP completed all three cases in **361.196 ms** per task on average. Skydive took **8,315.367 ms** on the same three cases, about **23.02 times** as long. SwiftUI finished its two completed cases in 391.741 ms on average. Both were faster than the corresponding historical observations. The pause rules out a complete three-case timing comparison for SwiftUI.

These are separate sessions with prepared windows, a fixed local parser and a small set of known tasks. The ratio applies only to the three case-matched tasks above. It cannot predict general computer-use performance or long-run reliability.

### Repeated cases

| Case | SwiftUI completed | Mean task | MCP completed | Mean task |
| --- | ---: | ---: | ---: | ---: |
| Digits | 4/4 | 386.175 | 4/4 | 387.234 |
| Separators | 2/3 | 383.942 | 3/3 | 369.587 |
| Versions | 3/3 | 383.432 | 3/3 | 391.071 |

The two later SwiftUI separator attempts both finished. The longest full step in either client was the first SwiftUI drop in round 3 at 177.196 ms. MCP's longest step took 171.602 ms in round 1. All 57 recorded cross-window drags produced the requested paths in order. The original sample files stayed intact.

## Timing and scoring

- We used the same signed test bundle and Rapid speed as the distinct-name run. Both clients used the native pointer. We submitted 20 tasks in alternation with no warmup submissions.
- The clock starts at SwiftUI Run, direct Codex app-server invocation of `reflexlab_drag`, or Return in the historical Skydive session. An independent Accessibility observer reads TextEdit. Each step ends when the next correct path first appears and survives in the final sequence. The first includes submission. Later steps include returning to Finder.
- The three full paths must appear exactly once in order within 75 seconds. Heading position and separators can vary. Any corrections within a submission count toward elapsed time. The final one-second stability check, workspace setup, input staging, cleanup and Codex model deliberation are excluded.
- The per-client target requires ten first-submission completions and both mean and nearest-rank P95 at or below 178 ms across 30 steps. P95 here uses ranks 26 of 27 for SwiftUI, 29 of 30 for MCP and 9 of 9 for Skydive. Three-decimal reporting preserves the CSV values. Observer resolution is coarser.

## Recalculate

With Python 3.11 or newer, run these commands from the repository root. They read [the 20 new submissions](data/desktop-drag-similar.csv) and [the original three-client experiment](data/desktop-drag-challenge.csv) offline.

```sh
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-similar.csv
python3 -m scripts.summarize_drag docs/data/desktop-drag-challenge.csv
python3 -m scripts.drag_challenge
```

Use `all_verified` for the first table and `matched` for the chart. The last command prints the original instructions, file creation orders and historical settings. To repeat the new schedule, [prepare the sample workspace](desktop.md#drag-files-from-finder-into-textedit) with `rapid` in place of `normal`, cycle the three cases three times, then finish with digits. Run SwiftUI followed by MCP for each pair. Raw JSON stays local.
