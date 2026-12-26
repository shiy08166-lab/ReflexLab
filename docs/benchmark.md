# Benchmark protocol

## Run a matched pair

~~~sh
reflexlab bench --seed 1729 --repeats 5 --out reports/a.json
reflexlab bench --seed 1729 --repeats 5 --out reports/b.json
reflexlab compare reports/a.json reports/b.json
~~~

Run `python scripts/benchmark.py` to automate two five-repeat smoke runs. Add `--site books --chrome` for two live sandbox runs with installed Chrome.

A positive delta means the second run took longer. Compare rejects mismatched protocol fields and incomplete or failed workloads. Match browser versions, hardware, network and thermal state separately. The exact-label example tests reporting. For substantive model evaluation use cloud mode or bring an adapter implementing the same candidate contract.

The four synthetic tasks each contain three stages with six choices. The test stops a task on an unverified stage. Task success requires every stage. In cloud mode the planner receives the goal, the decision model receives one intent and the visible choices, and only the verifier has the expected ID. A confidence below 0.8 skips the first click by default. A fallback cannot erase a recorded wrong click. Local lexical scores are heuristic.

## What a report measures

- `protocol` identifies the fixture, seed, execution mode, repeat count and configuration. `requests` counts cloud attempts.
- `summary` counts tasks and steps against their planned totals. `completed` describes execution of the suite. Check `tasks_ok` for actual success. A completed suite may include failed tasks.
- `run` contains per-task and per-stage observations. Native timing includes the UI update, candidate selection, click and verification. Initial planning is reported separately. A missing or aborted stage does not contribute a zero.
- Browser time starts after setup. The bookstore starts planning and preparation at the first step. Consecutive verification timestamps count overlap once. Use `including_warmup_ms` to charge the optional HEAD request to the first step. Other page loads can overlap. Do not add all navigation durations together.
- P95 is the observation at rank ceil(0.95 × n) after sorting. With 12 or fewer steps it equals the maximum. One run is a diagnostic, not evidence of stable tail performance.

## Blue-square reaction test

**The 24.2× ratio applies only to this blue-square reaction test.** It
compares mean latency per hit (727.016 ms for Skydive divided by 30.006 ms
for ReflexLab). This comparison does not establish an advantage
in general cross-application tasks such as planning a workflow, reading a
web page or switching apps.

### Results over three minutes per system

| System | Mean (ms) | P95 (ms) | Hits / clicks | Click accuracy | Clicks/min | Hits / targets |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 30.006 | 33.610 | 5,985 / 5,985 | 100% | 1,995 | 5,985 / 5,988 (99.95%) |
| Skydive | 727.016 | 880.640 | 246 / 246 | 100% | 82 | 246 / 249 (98.80%) |

Click accuracy divides hits by clicks. Each round ended with one square
still on screen. Those six unfinished targets count toward the total shown
but contribute no clicks or latency samples.

### Six rounds in execution order

| Round | System | Mean (ms) | P95 (ms) | Hits / clicks | Click accuracy | Clicks/min |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | ReflexLab | 29.276 | 32.477 | 2,045 / 2,045 | 100% | 2,045 |
| 2 | Skydive | 747.984 | 879.207 | 80 / 80 | 100% | 80 |
| 3 | ReflexLab | 29.909 | 33.331 | 2,001 / 2,001 | 100% | 2,001 |
| 4 | Skydive | 748.373 | 949.513 | 80 / 80 | 100% | 80 |
| 5 | ReflexLab | 30.877 | 34.159 | 1,939 / 1,939 | 100% | 1,939 |
| 6 | Skydive | 687.644 | 841.238 | 86 / 86 | 100% | 86 |

### How the test worked

The two systems alternated in the same AppKit window on one Mac, with
ReflexLab first in every pair. Each 60-second round started with the same
sequence of blue squares on a 16 × 16 grid of 36-point cells. At the start
of each round, the window reset Python's random generator to seed 1729.
It drew cell IDs with `randrange(256)`, skipped consecutive repeats and
advanced one target per click.

ReflexLab captured the grid with ScreenCaptureKit. Its local `ColorDecision`
classifier chose a cell from the pixels, excluding the last prediction.
Quartz delivered the click. The classifier had no access to the target
sequence. Skydive used its desktop app with the existing settings. The
test did not record its model speed setting. This separate experiment
used a dedicated test window outside the public `reflexlab bench` modes.

The window timed each hit from submitting the draw command to receiving
the left mouse button release. It recorded the source process and checked
the release coordinates against the target cell. Timing excluded setup,
including a retry to send the first Skydive instruction before its clock
started. We pooled individual hits for each system and took P95 at rank
`ceil(0.95 × hits)`. Clicks per minute use the full 180 seconds per system.

### Same-target comparison

The faster system reached more targets. To compare identical positions,
we also used only the first 80 clicks in every round, the length of the
shortest run. Across 240 hits per system, mean latency was 30.251 ms for
ReflexLab and 726.899 ms for Skydive (24.0×). P95 was 33.663 ms and
880.640 ms, respectively.

## Live GitHub stability results

**10/10 workflows completed on the first attempt.** Each PR passed both
Python test jobs, code quality and offline benchmark regression on CI attempt
one (40/40 jobs). Trial 5 had a connection error on its first CI read. The
next polls recovered without resubmitting the PR or rerunning CI.

### What ran

The agent ran sequentially from base commit `864ed3c`, using ten
[isolated worktrees](isolated-trials.md) and the same three reviewed files.
Each trial created a local branch, committed while uploading one Git tree,
published the matching commit and remote branch, then opened a PR. The
[watcher](ci-watch.md) matched the PR head, verified all four jobs and
confirmed that the PR was still open. Merging was outside the timed task.

| Measurement | Samples | Mean | P95 |
| --- | ---: | ---: | ---: |
| Local rule decision | 40 | 0.006 ms | 0.013 ms |
| Action response | 40 | 1,160.33 ms | 3,226.25 ms |
| Setup through verified PR | 10 | 10.57 s | 25.57 s |
| CI wait and final verification | 10 | 37.16 s | 54.01 s |
| End to end | 10 | 47.73 s | 62.04 s |

### Where response time went

| Action | Mean (ms) | P95 (ms) |
| --- | ---: | ---: |
| Create local branch | 32.81 | 35.87 |
| Commit locally and dispatch tree upload | 170.78 | 189.94 |
| Publish remote commit and branch | 2,731.44 | 3,739.42 |
| Create PR | 1,706.30 | 2,517.70 |

The pooled response P95 was trial 2's publication, the third slowest of
40 observations. All five slowest responses were publications. This step
includes any remaining tree upload time and the commit and branch writes.
Local responses include local verification. Remote responses end at the
write acknowledgement. Subsequent readbacks count toward total time.
Only the pooled decision metric met the 178 ms target for both mean and P95.

### Individual trials

| Trial | Through PR (s) | CI wait (s) | End to end (s) |
| ---: | ---: | ---: | ---: |
| 1 | 11.24 | 37.22 | 48.46 |
| 2 | 8.02 | 49.73 | 57.75 |
| 3 | 12.00 | 37.76 | 49.76 |
| 4 | 9.07 | 42.35 | 51.41 |
| 5 | 25.57 | 23.42 | 48.99 |
| 6 | 8.03 | 54.01 | 62.04 |
| 7 | 7.82 | 41.61 | 49.44 |
| 8 | 9.03 | 29.92 | 38.94 |
| 9 | 6.55 | 25.20 | 31.75 |
| 10 | 8.35 | 30.37 | 38.72 |

Totals use unrounded durations. Timing starts after worktree preparation
and credential retrieval. It includes client setup, preflight, publication,
polling intervals, network delays and final verification. CI wait accounted
for 77.9% of total time. It includes time outside the GitHub runners.

The [summary tool](ci-summary.md) pools individual steps before computing
nearest-rank P95. With ten observations per action or phase, P95 equals the
maximum. These trials used a deterministic planner with zero model calls.
The results describe this workload and sample only. They cannot establish
long-term reliability, general computer-use performance or model speed.

## Live checks during release preparation

One Chrome run per site with no model keys. Times in milliseconds, excluding setup. English routes run different tasks, so the rows are not a leaderboard.

| Route | Verified | Mean | P95 |
| --- | ---: | ---: | ---: |
| Apple US, search iPhone, select Accessories, verify first product | 3/3 | 1250.93 | 1567.80 |
| Books to Scrape, Travel, first book, home | 3/3 | 1256.44 | 1591.43 |
| Sanmin, four search/filter/detail tasks, warm-up separate | 12/12 | 1018.23 | 2584.71 |
| Same Sanmin sample, warm-up included | 12/12 | 1243.19 | 3091.22 |

Sanmin local operation time averaged 53.49 ms with P95 82.59 ms. Waiting for pages on the critical path averaged 964.67 ms. Five of twelve full steps finished within 178 ms. The target was missed. Waterstones presented an access challenge during site selection and was excluded from the runnable suite.

## Historical experiments

The [original study notes](history.zh-CN.md) include failed attempts and experimental variants. The numbers below summarize the earlier runs, separate from this release check.

| Experiment | Tasks | Step mean (ms) | P95 (ms) |
| --- | ---: | ---: | ---: |
| Glance with MLX, 320 px | 20/20 | 519.62 | 1016.13 |
| Jev screenshot | 20/20 | 1080.75 | 1524.13 |
| Qwen screenshot | 20/20 | 394.75 | 744.00 |
| Qwen text and in-process AX | 20/20 | 158.08 | 175.66 |
| Cross-application AX | 20/20 | 160.15 | 202.98 |
| Bookstore streamed response, warm-up included | 4/4 | 1076.30 | 2980.44 |

The earlier text fixture changed both representation and UI toolkit. Historical cloud trials included saved plans. The current cloud CLI requests fresh plans. The cross-application experiment is not a default public workload. No comparison with an external agent is implied.
