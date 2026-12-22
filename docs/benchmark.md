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
