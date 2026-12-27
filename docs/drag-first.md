# Rapid drag startup

**SwiftUI and Codex MCP each completed 10/10 tasks on the first submission. Both met the 178 ms target for mean and P95 full-step latency.** Of the 60 observed steps, 59 met the target individually. The first SwiftUI drop in round 8 took 179.257 ms.

## Results

Times are in milliseconds. Each row includes ten completed tasks and 30 individually observed steps. The #98 rows come from [the first Rapid run](drag-speed.md). The [Skydive baseline](drag-stability.md) uses all ten of its completed tasks on the same file orders. No new Skydive run took place.

| Client and session | Completed | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI · current | 10/10 | 130.914 | 172.092 | 392.743 | 399.4305 |
| Codex MCP · current | 10/10 | 133.942 | 164.512 | 401.825 | 400.8940 |
| SwiftUI · #98 | 10/10 | 133.992 | 182.357 | 401.977 | 399.5195 |
| Codex MCP · #98 | 10/10 | 132.158 | 191.289 | 396.475 | 398.6525 |
| Skydive · historical | 10/10 | 2,894.395 | 6,909.295 | 8,683.185 | 7,386.7655 |

SwiftUI had the shorter task in seven of ten new pairs. Its average task time fell by 9.23 ms from #98 and its step P95 fell by 10.265 ms. MCP improved its P95 by 26.777 ms while its average task took **5.35 ms longer**. The sessions used the same computer at different times, with SwiftUI always first. Small differences between means are hard to interpret given the sample size and observer interval.

## Full steps by position

| Client | Mean first step | Mean second step | Mean third step | Steps ≤ 178 ms | 178 ms minus P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 154.480 | 124.679 | 113.584 | 29/30 | 5.908 |
| Codex MCP | 149.192 | 136.868 | 115.764 | 30/30 | 13.488 |

Both clients recorded a faster first step in seven of their ten corresponding rounds. Mean first-step latency fell by 17.199 ms for SwiftUI and 17.532 ms for MCP. Later steps absorbed some of that gain. MCP's second and third steps rose from 122.413 and 107.339 ms to 136.868 and 115.764 ms.

Nearest-rank P95 is the 29th of each client's 30 sorted full steps. The maxima were 179.257 ms in SwiftUI and 176.549 ms in MCP. All submissions and first drops count. A passing P95 allows one step above 178 ms in this sample.

## Full task times by round

| Round | First file | SwiftUI | Codex MCP | #98 SwiftUI | #98 MCP | Historical Skydive |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Ocean.txt | 353.311 | 405.987 | 380.977 | 382.142 | 6,132.493 |
| 2 | Pine.txt | 389.810 | 391.003 | 409.094 | 408.602 | 17,806.854 |
| 3 | Coral.txt | 398.859 | 397.433 | 381.235 | 409.793 | 5,940.383 |
| 4 | Pine.txt | 343.934 | 381.468 | 406.356 | 418.155 | 6,819.322 |
| 5 | Coral.txt | 403.832 | 421.102 | 427.464 | 399.974 | 7,954.209 |
| 6 | Ocean.txt | 391.318 | 401.170 | 420.688 | 378.391 | 10,071.892 |
| 7 | Coral.txt | 400.002 | 403.880 | 425.316 | 384.909 | 6,147.786 |
| 8 | Ocean.txt | 407.583 | 377.177 | 385.187 | 412.699 | 8,663.053 |
| 9 | Pine.txt | 425.031 | 438.408 | 390.766 | 397.331 | 10,756.983 |
| 10 | Ocean.txt | 413.755 | 400.618 | 392.683 | 372.755 | 6,538.880 |

## First-drop diagnostics

| First-drop mean | SwiftUI | #98 SwiftUI | Codex MCP | #98 MCP |
| --- | ---: | ---: | ---: | ---: |
| First full step | 154.480 | 171.679 | 149.192 | 166.724 |
| Readiness checks | 15.538 | 28.049 | 14.931 | 29.862 |
| Monitor activation | 2.402 | — | 2.233 | — |
| Approach | 28.910 | 28.581 | 32.108 | 28.404 |
| First move command | 14.688 | — | 17.375 | — |
| Press to first held movement | 5.536 | — | 4.262 | — |
| Held movement | 47.627 | 47.889 | 41.332 | 42.976 |
| Worker confirmation | 32.924 | 37.903 | 32.948 | 39.226 |

Window readiness checks took about half as long as before. Movement toward the first file did not get faster. Monitor activation runs during readiness checks and the first move falls inside the approach. The worker times its own confirmation after release. The independent observer measures when each path first appears. These numbers overlap and should not be added. A dash means the earlier build did not record that diagnostic.

### Implementation

- During local workspace preparation, create a listen-only monitor and immediately disable it. Resolve the expected disable notification before publishing the one-use grant. Fall back to a fresh monitor on submission if that notification never arrives. Enable it and check for takeover before motion.
- Read Finder focus and window geometry in pairs, falling back to separate reads if necessary. Continue checking dialogs and minimized windows separately. Keep two consistent source readings. Check the document again after the route scan and before pressing.
- Schedule the first approach movement immediately after the input and window checks. Reduce the wait after pressing from 3 to 1 ms and schedule the next held waypoint at 4 ms instead of 6 ms. Keep the same bounded route, final in-document movement and release checks. A stop after pressing releases once and ends the transfer.
- Mark each requested Rapid gesture as user-initiated on macOS. The activity ends before the next pause or confirmation wait and allows idle system sleep. Browser mode remains the default.

## Protocol and limits

We fixed revision `973675f` and the twenty submissions before measurement. The comparison with #98 (`7aa4432`) used identical Chinese instructions, file orders, window sizes, input staging, observer and [ordered-path scoring](ordered-drag.md). Both sessions used Rapid and a SwiftUI panel beside the sample windows. Each round ran SwiftUI then Codex MCP on new scratch files. The three orders rotate through Ocean, Pine and Coral. No pointer movement was staged before submission.

Timing starts before **Run** or a direct `reflexlab_drag` invocation through the Codex app server. The historical Skydive timer started before Return. Steps end on the first observation of each surviving path prefix in TextEdit. The first includes submission. Later steps include the return to Finder. The three full paths must appear exactly once in order within 75 seconds. Header placement and separators may vary. Corrections within a submission count toward the elapsed time. The final one-second stability hold is excluded.

The monitor recorded 60 cross-window drags and 60 matching document edits. Source files stayed intact. No approach needed a retry. No formal task was restarted or dropped. We kept 24 development and calibration records outside the scored trials.

The independent observer waits about 10 ms between reads, plus system overhead. The published summaries follow the same three-decimal CSV pipeline as #98. Display precision exceeds the observer's physical resolution. Recomputing directly from the original timestamps changes the displayed means by at most 0.001 ms.

Workspace preparation averaged 6.14 s for SwiftUI and 5.96 s for MCP. Input staging averaged 1.55 s and 0.26 s respectively. Including those two phases gives **8.08 s and 6.62 s** per task, including deliberate harness waits. The main metrics exclude preparation, staging, cleanup and Codex model deliberation. These observations cover three sample files on one Mac. They cannot establish general desktop or browser performance.

### Recheck the summaries

[Prepare a local sample drag](desktop.md#drag-files-from-finder-into-textedit) with Rapid to try the workflow. To recompute the published aggregates offline, use Python 3.11 or later at the repository root.

~~~sh
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-first.csv
python3 -m scripts.summarize_drag --reflexlab-only docs/data/desktop-drag-speed.csv
python3 -m scripts.summarize_drag docs/data/desktop-drag-stability.csv
~~~

Use `all_verified` for the five rows above. The [README](../README.md#benchmark-results) chart restricts historical three-way timing to the seven rounds all three clients completed together. That explains its 9.45 s Skydive mean. The public CSVs contain anonymous timings. Raw observations stay local.

[Rapid startup CSV](data/desktop-drag-first.csv) · [Previous Rapid CSV](data/desktop-drag-speed.csv) · [Historical CSV](data/desktop-drag-stability.csv)
