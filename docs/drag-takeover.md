# Takeover checks on similar filenames

**SwiftUI finished 10/10. Codex MCP finished 9/10.** Both stayed below 178 ms for mean and P95 full steps. SwiftUI met the combined target. MCP paused on input in round 10, before the first drop. The [previous ten Skydive runs](drag-similar.md) supply the historical comparison.

## All submissions

Completion uses every first submission. Each timing column uses that client's completed tasks. Times are in milliseconds.

| Client | Completed | Steps ≤ 178 ms | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 10/10 | 30/30 | 132.934 | 165.330 | 398.802 | 398.072 |
| Codex MCP | 9/10 | 26/27 | 136.181 | 175.924 | 408.543 | 406.678 |
| Skydive · historical | 10/10 | 0/30 | 3,143.397 | 6,732.179 | 9,430.190 | 8,619.682 |

The first MCP step in round 1 took 181.140 ms. It was the only completed ReflexLab step over 178 ms. The goal requires ten first-submission finishes and both latency statistics at or below 178 ms across 30 steps. The observed MCP P95 uses rank 26 of 27. SwiftUI and Skydive use rank 29 of 30.

## What changed

In the [earlier run](drag-similar.md), the second SwiftUI submission paused before any document edit. Its receipt recorded only `takeover`. The actual trigger remains unknown.

- The SwiftUI panel used to start hiding after the local worker replied. A prepared worker can move the pointer before that reply. SwiftUI now requests dismissal before sending a Rapid drag and flushes the window update just after writing the request. This lets the input monitor arm while the window updates. On rejection, SwiftUI restores the panel and draft.
- During a Rapid approach, the first position sample can still show the previous waypoint. If the requested endpoint matches the last move and the sample is within two points of the preceding waypoint, the worker checks input and focus again and takes one more reading. The final two-point tolerance, Accessibility hit test and checks before pressing still apply. The worker adds no delay, never corrects the cursor or resumes automatically, and skips this second read while holding the button.
- A pre-press pause now reports a coarse `takeover_cause` in the desktop status shared with MCP. The categories cover input, monitoring, focus, pointer position and window checks. The diagnostic records no key content. See [desktop operation](desktop.md#drag-files-from-finder-into-textedit).

### Checks outside the score

A deliberately stale reading reproduced a pause on the old worker. In eight pre-press probes on the selected version, the normal case and a single stale reading reached the test stop before button-down. The other six paused as intended.

| Signal | How it was exercised | Outcome |
| --- | --- | --- |
| Independent pointer movement | Separate macOS event posted within the sample area | Paused on input |
| Keyboard input | Injected callback without sending a key | Paused on input |
| Monitor timeout | Injected tap notification | Paused on monitor loss |
| Lost focus | Injected focus result | Paused on focus loss |
| Persistent displacement | Repeated stale sample | Paused on position mismatch |
| Stale reading plus input | Injected callback during the position check | Paused on input |

The test blocked every press. A separate rejection check preserved the draft without creating a task. These checks exercise the input path with controlled signals. They do not cover every physical input device. Neither client needed a position recheck in the 57 completed steps. The retest cannot identify which change, if any, prevented the previous pause.

## Ten rounds

The signed test build used revision `5b08a28` on the same Mac. SwiftUI went first in each pair. Both clients used Rapid. Each trial used fresh Finder samples and a blank TextEdit drop list. The three [original prompts and orders](../scripts/drag_challenge.py) repeated in a 4/3/3 schedule. The historical column uses the ten separate Skydive submissions from #100 in their original order and default mode. No additional Skydive runs were made.

| Round | Case | SwiftUI task | MCP task | Skydive task · historical |
| ---: | --- | ---: | ---: | ---: |
| 1 | Digits | 378.204 | 443.409 | 9,550.566 |
| 2 | Separators | 393.248 | 423.164 | 9,597.550 |
| 3 | Versions | 380.320 | 451.706 | 7,379.414 |
| 4 | Digits | 415.020 | 432.692 | 7,097.252 |
| 5 | Separators | 391.669 | 381.980 | 8,711.191 |
| 6 | Versions | 417.767 | 402.422 | 6,138.296 |
| 7 | Digits | 402.896 | 344.556 | 7,787.705 |
| 8 | Separators | 392.053 | 406.678 | 10,273.489 |
| 9 | Versions | 411.242 | 390.276 | 8,528.173 |
| 10 | Digits | 405.601 | Paused | 19,238.268 |

The desktop was busy before submission 20. The harness stopped at its idle check and preserved the first 19 results. Once idle, it issued the last MCP call once. The observer saw a pause after **53.352 ms**. The worker reported `takeover_cause=input`, which can reflect a foreign event or a held button or modifier. The signal does not identify its source. There were zero observed crossings and zero document edits. We counted an incomplete submission, left its time fields blank and did not retry.

**The [README chart](../README.md#benchmark-results) uses rounds 1–9**, where all three finished. Mean task times on those rounds were 398.047 ms for SwiftUI, 408.543 ms for MCP and 8,340.404 ms for Skydive. SwiftUI finished first five times and MCP four times. The section for the earlier Rapid test excludes round 2, when SwiftUI paused. This explains why the same historical Skydive data yields different chart averages.

On each client's completed pairs, Skydive took 23.65 times as long as SwiftUI across ten rounds and 20.42 times as long as MCP across nine. The last historical Skydive task took 19.238 seconds, so including it matters. Compared with the prior ReflexLab build on rounds completed by the same client in both sessions, SwiftUI averaged 14.655 ms longer per task and MCP 26.606 ms longer. The sample is too small to attribute those changes to code.

## Timing and verification

The timer starts at SwiftUI Run, direct `reflexlab_drag` invocation through the Codex app-server, or Return in the historical Skydive session. An independent Accessibility observer watches TextEdit. Each step ends at the first observation of the next path that survives in the correct sequence. Later steps include travel back to Finder. Each path must occur exactly once and in order within 75 seconds. Corrections in the original attempt count toward elapsed time. Heading placement, line breaks and separators can vary.

The observer sleeps 10 ms between reads, plus system overhead. The printed decimals preserve the CSV data. They exceed the observer's effective resolution. The final one-second stability hold, cleanup, fixture preparation, input staging and Codex model deliberation are outside the score. Adding fixture preparation and input staging to each client's finishes gives means of **7.482 s** for SwiftUI, **6.614 s** for MCP and **15.184 s** for historical Skydive. These include deliberate waits in the harness.

ReflexLab used a local parser with a limited grammar and known sample windows. The runs are from separate sessions on one machine. They establish neither general desktop performance nor an OSWorld score.

### Recompute the tables

The [new CSV](data/desktop-drag-takeover.csv) contains only the 20 current submissions. The chart joins the last ten rows of the [earlier CSV](data/desktop-drag-similar.csv) after checking the round and file order. Raw desktop records stay local.

~~~sh
python3 -m scripts.summarize_drag docs/data/desktop-drag-takeover.csv --reflexlab-only
python3 -m scripts.benchmark_table
python3 -m unittest discover -s tests -p test_benchmark_table.py
~~~
