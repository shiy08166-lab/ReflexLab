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

## Desktop and MCP with identical instructions

Each client received the same instruction for each site. We submitted the full text through the [SwiftUI panel and Codex MCP](desktop.md#named-catalog-results) and through Skydive for Mac. ReflexLab used the local parser and the [generic locator](catalog.md) in revision `27bf822`. The request specified the search term, filter, named result and, when necessary, a different expected heading. No client received a precomputed action plan, target URL or element selector.

> 在 Arduino Official Store 搜索“uno”，筛选“Board”，打开“Arduino Uno Rev3”。只用当前测试网页的控件，看到详情标题后停止。

> 在 Adafruit 搜索“keyboard”，筛选“Mechanical Keyboards”，打开“Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases”。只用当前测试网页的控件，看到详情标题后停止。

> 在 Project Gutenberg 搜索“austen”，筛选“Authors”，打开“Austen, Jane”，确认标题为“Books by Austen, Jane”。只用当前测试网页的控件，看到详情标题后停止。

### Timing and verification

- Each trial used a fresh visible Chrome for Testing 161.0.8219.4 session on one Mac with a 1390 × 776 viewport, US English locale and the public catalog already open. The three starting points are listed in [the locator guide](catalog.md). For ReflexLab we loaded the installed app’s prepared-page worker in the test harness so the observer could inspect the same tab. The observer supplied no clicks, selections or navigation.
- Timing began at **Run** in SwiftUI, the registered `reflexlab_shop` invocation through the Codex CLI app server, or **Return** in Skydive. The MCP call passed only `goal`. It did not include a Codex model turn. The clock included subsequent page loads. It excluded client setup, browser launch, initial page load, instruction entry and final narration.
- An independent observer required a rendered search page with the right query, the filtered URL with the visible target link, then the expected URL and visible heading, in order. It checked every 43 ms plus browser overhead and had a 120 s deadline. A single trailing wildcard was valid only when the visible search field still showed the original term. ReflexLab also needed a completed three-step receipt from the installed engine.
- Each client occupied each position twice. All 18 submissions count toward the verification rates. Two setups ended before submission and do not enter the denominator. Only groups with three verified results contribute to comparative timing. Step times are differences between successive observations. P95 uses the nearest rank and equals the observed maximum in each table.

### Primary series

![Elapsed time and verification counts for the primary series and follow-up.](images/natural-catalogs.svg)

| Catalog | Pass | Order | SwiftUI | MCP | Skydive |
| --- | ---: | --- | ---: | ---: | ---: |
| Arduino | 1 | SwiftUI → Skydive → MCP | 4.100 s | 3.423 s | Timeout |
| Adafruit | 1 | Skydive → MCP → SwiftUI | 1.635 s | 1.702 s | Timeout |
| Project Gutenberg | 1 | MCP → SwiftUI → Skydive | 2.083 s | Missing evidence | 20.259 s |
| Project Gutenberg | 2 | Skydive → SwiftUI → MCP | 1.686 s | 2.015 s | 10.789 s |
| Adafruit | 2 | SwiftUI → MCP → Skydive | 1.886 s | 2.174 s | 13.617 s |
| Arduino | 2 | MCP → Skydive → SwiftUI | 3.139 s | 4.427 s | 16.481 s |

Three groups qualified, one per catalog. This gives three task times and nine step times per client.

| Client | Verified / submitted | Mean task | Task P95 | Mean step | Step P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 6/6 (100%) | 2.237 s | 3.139 s | 0.746 s | 1.144 s |
| ReflexLab via Codex MCP | 5/6 (83.3%) | 2.872 s | 4.427 s | 0.957 s | 1.937 s |
| Skydive | 4/6 (66.7%) | 13.629 s | 16.481 s | 4.543 s | 10.709 s |

The first verified search page accounted for the largest gap in this series. It appeared after 0.70 s on average in SwiftUI, 0.88 s through MCP and 7.51 s in Skydive. These intervals include page loading and verification. They cannot isolate model reasoning time. ReflexLab recorded an average of 0.13 ms for parsing in SwiftUI and 0.45 ms through MCP across all attempts. The MCP tool acknowledged the request in 5.72 ms on average, well before the site finished loading.

On Arduino, Skydive showed a pause during the first timeout. On Adafruit, the observer could not confirm that the submitted instruction reached the agent. Neither timeout measures model processing time. A later prompt to continue was acknowledged during the first Gutenberg run. That elapsed time includes the pause. On the first MCP Gutenberg run the desktop receipt showed all three steps and the observer saw the expected navigation sequence. It did not capture the visible link on the filtered page, so the run received no credit. All original outcomes were retained.

Across both ReflexLab clients, the primary series produced 32 DOM selections and four accessibility matches for Adafruit's search field. These totals include the receipt with missing external evidence. No live task needed OCR. A separate offline check in each installed client required a DOM search field, an accessibility-only filter and a canvas label read by macOS Vision. [Run the offline check](catalog.md#check-all-three-routes-offline).

### Separate follow-up

After the pause cleared, we ran each client once per site with the same commands, code, browser and verification rules. The observer waited 10 ms between checks plus browser overhead to reduce the chance of missing a brief intermediate page. We kept this series separate because both the observation interval and the initial client state changed.

| Catalog | Pass | Order | SwiftUI | MCP | Skydive |
| --- | ---: | --- | ---: | ---: | ---: |
| Arduino | 1 | SwiftUI → Skydive → MCP | 3.401 s | 3.343 s | 11.793 s |
| Adafruit | 1 | Skydive → MCP → SwiftUI | 1.861 s | 2.158 s | 10.396 s |
| Project Gutenberg | 1 | MCP → SwiftUI → Skydive | 2.382 s | 2.182 s | 10.839 s |

| Client | Verified / submitted | Mean task | Task P95 | Mean step | Step P95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 3/3 (100%) | 2.548 s | 3.401 s | 0.849 s | 1.755 s |
| ReflexLab via Codex MCP | 3/3 (100%) | 2.561 s | 3.343 s | 0.854 s | 1.882 s |
| Skydive | 3/3 (100%) | 11.009 s | 11.793 s | 3.670 s | 6.697 s |

All three groups qualified. SwiftUI and MCP finished ahead of Skydive on each site. Their mean task times differed by 13 ms. The sample is too small to distinguish the two ReflexLab clients reliably or infer general success rates. No matched step in either series met the 178 ms target.

**Starting with a closed browser.** In separate checks the app recorded 9.51 s for SwiftUI on Adafruit and 9.00 s for MCP on Gutenberg, including launch and initial page load. These checks used different sites and are excluded from both tables.

## Generic catalog comparison

We tested the [generic locator](catalog.md) on three public sites without dedicated adapters. Each pair used the same search text, filter and named result. Each tool ran twice per site, once first and once second. Pass one visited Arduino, Adafruit and Project Gutenberg in that order. Pass two reversed both site and tool order.

| Site | Search | Filter | Required result |
| --- | --- | --- | --- |
| Arduino Official Store | `uno` | Board | Arduino Uno Rev3 |
| Adafruit | `keyboard` | Mechanical Keyboards | Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases |
| Project Gutenberg | `austen` | Authors | Austen, Jane, with the heading “Books by Austen, Jane” |

### What counted as a completed task

A separate observer required three events in order on the same origin. It had to see a rendered search page with the submitted query, a filtered URL with the intended result link, then the correct detail URL with the visible heading. The observer knew the expected routes. The locator received only the starting page and labels. Seeing a product URL alone earned no credit.

Each trial used a fresh Chrome for Testing 161.0.8219.4 profile on the same Mac, with a 1390 × 776 viewport and US English locale. The websites were live. The start page was ready before timing began. ReflexLab ran a structured goal through the Python browser driver. Skydive received a natural-language request through its Mac interface. Timing began at driver invocation or Return and ended at the first verified heading. Browser startup, initial page load, preparing the instruction and final narration were excluded. The observer sampled about every 43 ms plus browser overhead, with a 120 s deadline. A tool could stop sooner.

### Original paired observations

![The original check verified four of six tasks per tool. Both Arduino passes lacked complete evidence.](images/generic-catalogs.svg)

| Site | Pass | First tool | ReflexLab | Skydive |
| --- | ---: | --- | ---: | ---: |
| Arduino | 1 | ReflexLab | Unverified | Unverified |
| Adafruit | 1 | Skydive | 1.661 s | 11.361 s |
| Project Gutenberg | 1 | ReflexLab | 1.920 s | 14.167 s |
| Project Gutenberg | 2 | Skydive | 7.090 s | 10.525 s |
| Adafruit | 2 | ReflexLab | 1.578 s | 7.943 s |
| Arduino | 2 | Skydive | Unverified | Unverified |

| Measure | ReflexLab | Skydive |
| --- | ---: | ---: |
| Verified tasks among all submissions | 4/6 (66.7%) | 4/6 (66.7%) |
| Mean elapsed time across the four mutually verified pairs | 3.062 s | 10.999 s |
| Task P95 across the same four pairs | 7.090 s | 14.167 s |
| Mean step time across 12 verified steps per tool | 1.021 s | 3.666 s |
| Step P95 across those 12 steps | 5.891 s | 8.287 s |

Step times are differences between consecutive observations, including page waits. Each P95 here equals the largest observation. One Gutenberg detail page accounted for 5.89 s of the 7.09 s ReflexLab run. Four matched completions give little information about tail performance or general computer use. The two input formats also require different amounts of interpretation.

Across all attempts, ReflexLab selected 12 controls by DOM text and two by Chromium accessibility name. These counts include the two Arduino search fields. Both accessibility matches located Adafruit's search field. No original run used vision. A separate forced OCR check on the public Gutenberg page found “Austen, Jane” and verified the author heading. Recognition and hit testing took 0.93 s in that single check. The offline fixture also exercised all three routes.

### Arduino and the query check

The original locator and observer required the exact query value. ReflexLab found the search field twice and stopped after about 38 s each time without confirming search. Skydive reached the correct product URL at 10.48 s and 11.68 s. The observer lacked evidence for the preceding search and filter in both attempts and waited until the 120 s deadline. These deadlines are excluded from completion times. The observations cannot establish which controls Skydive used.

A later search diagnostic showed the site appending a wildcard (`uno*`) to the URL while its visible field still read `uno`. The original reports do not retain every URL, so this is a plausible explanation for missed observations. The revised locator accepts one trailing wildcard only when a visible search input still contains the exact submitted text. The target link, filter and heading checks remain in place.

### Retest on all three sites

We repeated all 12 submissions with the revised query check. The Arduino pairs ran first. We then repeated Adafruit and Project Gutenberg with the same code and observer. The two blocks had identical source hashes, timing boundaries and browser settings. Each tool went first once per site. The order below is chronological. These sites had already been observed during the initial experiment.

| Site | Pass | First tool | ReflexLab | Skydive |
| --- | ---: | --- | ---: | ---: |
| Arduino | 1 | ReflexLab | 4.203 s | 12.621 s |
| Arduino | 2 | Skydive | 3.908 s | 10.895 s |
| Adafruit | 1 | Skydive | 1.673 s | 8.500 s |
| Project Gutenberg | 1 | ReflexLab | 2.736 s | 10.555 s |
| Project Gutenberg | 2 | Skydive | 1.893 s | 8.680 s |
| Adafruit | 2 | ReflexLab | 1.524 s | 8.583 s |

| Measure | ReflexLab | Skydive |
| --- | ---: | ---: |
| Tasks with all three steps verified | 6/6 | 6/6 |
| Mean elapsed time per task | 2.656 s | 9.972 s |
| Task P95 | 4.203 s | 12.621 s |
| Mean step time across 18 steps per tool | 0.885 s | 3.324 s |
| Step P95 | 2.096 s | 9.452 s |
| Mean time to search results | 0.882 s | 5.410 s |
| Mean time from search to verified filter | 0.743 s | 2.799 s |
| Mean time from filter to detail heading | 1.031 s | 1.763 s |

ReflexLab used DOM text 16 times and the browser accessibility tree twice. Neither pass needed OCR. All four Arduino submissions provided the original search text in a visible field alongside the wildcard in both the search and filter URLs. Both tools also reached the required filtered result and heading.

The mean elapsed time was 73.4% lower for ReflexLab on these six pairs. Most of the difference arose before the first verified search result. Each P95 still equals the largest observation. The small sample, prior exposure to these pages, live network and different input formats limit generalization. The trials do not isolate the cost of reasoning, measure arbitrary desktop automation or establish a 178 ms step time.

The [locator guide](catalog.md) includes all three commands. The initial run used source revision `005491d` and the retest used `0f7ec58`. The retest also rechecked the search form before submission and simplified selection when only one exact candidate remained. All published tables use rounded seconds. Means and percentiles use the original millisecond samples.

## Desktop shopping comparison

This earlier experiment used the [Desktop alpha](desktop.md) and its store-specific Chrome extension. Each run started from a neutral page with a single link to the store search. Skydive used the visible link and page controls. ReflexLab opened the same search URL in the extension's own tab. Observations began on Run or Return and ended when the selected link and visible detail heading matched. App startup, preparing the instruction and any final narration were excluded.

| Site and target | Pass | First tool | ReflexLab | Skydive |
| --- | ---: | --- | ---: | ---: |
| Apple US, second iPad accessory | 1 | Skydive | 5.68 s | 8.97 s |
| Apple US, second iPad accessory | 2 | ReflexLab | 1.40 s | 5.99 s |
| Sanmin, second Traditional Chinese Python book | 1 | ReflexLab | 16.54 s | 16.24 s |
| Sanmin, second Traditional Chinese Python book | 2 | Skydive | 12.14 s | 15.02 s |

Both systems verified the same iPad keyboard and *Head First Python*. Each pair shared one browser profile. The second system could benefit from the first system's cache. The second pass reversed the order on a new profile. Each tool verified four tasks. One unpaired ReflexLab preflight, three unsubmitted Skydive composer setups, two development timeouts on Sanmin and separate control checks were outside these four pairs. The small sample and website variability limit comparisons beyond these tasks.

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
