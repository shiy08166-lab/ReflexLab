# Benchmark protocol

## Run a matched pair

~~~sh
reflexlab bench --seed 1729 --repeats 5 --out reports/a.json
reflexlab bench --seed 1729 --repeats 5 --out reports/b.json
reflexlab compare reports/a.json reports/b.json
~~~

Run `python scripts/benchmark.py` to automate two five-repeat smoke runs. Add `--site books --chrome` for two live sandbox runs with installed Chrome.

A positive delta means the second run took longer. Compare rejects protocol mismatches and incomplete or failed workloads. Match browser, hardware, network and thermal state separately. Exact labels test reporting. For model evaluation use cloud mode or a compatible candidate adapter.

The four synthetic tasks each contain three stages with six choices. The test stops a task on an unverified stage. Task success requires every stage. In cloud mode the planner receives the goal, the decision model receives one intent and the visible choices, and only the verifier has the expected ID. A confidence below 0.8 skips the first click by default. A fallback cannot erase a recorded wrong click. Local lexical scores are heuristic.

## What a report measures

- `protocol` identifies the fixture, seed, execution mode, repeat count and configuration. `requests` counts cloud attempts.
- `summary` counts tasks and steps against their planned totals. `completed` describes execution of the suite. Check `tasks_ok` for actual success. A completed suite may include failed tasks.
- `run` contains per-task and per-stage observations. Native timing includes the UI update, candidate selection, click and verification. Initial planning is reported separately. A missing or aborted stage does not contribute a zero.
- Browser time starts after setup. The bookstore starts planning and preparation at the first step. Consecutive verification timestamps count overlap once. Use `including_warmup_ms` to charge the optional HEAD request to the first step. Other page loads can overlap. Do not add all navigation durations together.
- P95 is the observation at rank ceil(0.95 × n) after sorting. With 12 or fewer steps it equals the maximum. One run is a diagnostic, not evidence of stable tail performance.

## Web readiness in Alpha 2

**Both clients verified the Apple US task on the first attempt. All six steps exceeded 178 ms.** The new build listens for tab and DOM changes, checks controls as they become usable and requests one anonymous product preload alongside local validation.

> Search Apple for iPhone, filter Accessories and open the first result

| Build and client | Search (ms) | Filter (ms) | Open (ms) | Mean step (ms) | P95 step (ms) | Task (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [#111](https://github.com/shiy08166-lab/ReflexLab/pull/111) · SwiftUI | 1,636.40 | 1,194.57 | 1,634.92 | 1,488.63 | 1,636.40 | 4,465.89 |
| Event-driven · SwiftUI | 1,228.38 | 2,213.24 | 918.33 | 1,453.32 | 2,213.24 | 4,359.97 |
| #111 · Codex MCP | 775.14 | 257.66 | 503.72 | 512.18 | 775.14 | 1,536.53 |
| Event-driven · Codex MCP | 926.11 | 398.76 | 501.79 | 608.89 | 926.11 | 1,826.66 |

Across the six steps, mean latency rose from 1,000.40 to **1,031.10 ms** (+3.07%) and P95 rose from 1,636.40 to **2,213.24 ms** (+35.25%). The mean time to open a detail page fell from 1,069.32 to 710.06 ms. Filtering took longer in both clients. The SwiftUI filter alone spent 2,194.90 ms waiting in the document for a verified selection and usable cards. These measurements cannot separate site response time from rendering and local checks.

**Planning and decisions.** Both clients requested a fresh `deepseek-flash` plan. SwiftUI received a valid plan in 828.73 ms. The MCP request produced no usable plan after 357.31 ms. The receipt records only the failure status. Both tasks used explicit local choices and completed without waiting for the plan. Qwen `decision-model` received **0 requests in 6 steps**. Task success was 2/2 and usable plans were 1/2, down from 2/2 in the previous build. Both planning attempts ended before their respective tasks finished.

**What the clock covers.** Each build used one SwiftUI task followed by one Codex app-server MCP tool call on the same Mac. The reference measurements come from the preceding run. Each task started with a fresh Chrome for Testing profile and a blank tab. The clock starts at engine admission, includes all in-task preloading, navigation and DOM verification, and stops at the verified product heading. Browser startup, model authorization and client setup are separate. The MCP client used no outer model turn. Both builds opened the same product and verified the same heading.

**What changed in Chrome.** The worker issued 11 inspection calls across the new runs, down from 28. A single call can now perform multiple DOM checks. Five of six outcomes were visible before the document finished loading. The two preload requests targeted the final product. The extension dispatched them only 12.4 ms and 4.5 ms before requesting navigation. Cache reuse is unknown. One task per client cannot establish long-term reliability or isolate any single optimization. With six steps, nearest-rank P95 is the maximum.

### Offline check of the verification delay

This separate check starts **when the page exposes the required state** and ends when the extension receives the matching inspection result. It excludes the time needed for the page to produce that state.

| Chrome worker | Verified states | Mean after readiness | P95 after readiness |
| --- | ---: | ---: | ---: |
| #111 · 110 ms polling | 15/15 | 64.92 ms | 113.00 ms |
| Event-driven | 15/15 | 9.85 ms | 36.60 ms |

A local fixture exposed an enabled category, a complete product card and a correct heading after staggered delays of 40, 80, 120, 160 and 200 ms per state. Each packaged worker saw the same five delay sequences. The previous build ran first. The fixture intercepted browser traffic, blocked the optional preload and used a local planner stub. These 30 observations are excluded from the live totals.

Run `node --test tests/desktop_extension.cjs` for the deterministic behavior tests. To compare your own live builds, follow [the one-task instructions](desktop-trial.md#authorize-one-live-task), keep the browser setup and goal fixed and [summarize each build separately](#summarize-your-own-model-runs).

## On-demand decisions in Alpha 2

**All four new tasks passed on the first attempt.** SwiftUI and Codex MCP each ran one search and one prepared drag on the same Mac. Both drags met the 178 ms target for mean and P95 per step. All six web steps exceeded it.

| Client and task | Prior task (ms) | New task (ms) | All work finished (ms) | New mean step (ms) | New P95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI · Apple US | 3,335.90 | 4,465.89 | 4,465.89 | 1,488.63 | 1,636.40 |
| Codex MCP · Apple US | 2,616.35 | 1,536.53 | 1,536.53 | 512.18 | 775.14 |
| SwiftUI · Finder to TextEdit | 1,701.54 | 332.78 | 445.06 | **110.93** | **141.18** |
| Codex MCP · Finder to TextEdit | 1,544.04 | 200.43 | 598.15 | **66.81** | **82.35** |

The original instructions were identical for both clients and versions.

> Search Apple for iPhone, filter Accessories and open the first result

> Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit.

The web runs used a new Chrome for Testing profile and the same extension. No target page was preloaded. The same product URL and heading were verified in all four completed searches across versions. The drags used Rapid speed and new sample files. The observer checked the full paths in order in TextEdit and verified the saved text.

### Model calls and timing

The earlier [every-step build](https://github.com/shiy08166-lab/ReflexLab/pull/110) used four fresh DeepSeek plans and **12 Qwen decision requests for 12 steps**. The [on-demand setting](desktop-trial.md#authorize-one-live-task) started a fresh `deepseek-flash` plan on 4/4 tasks and made **0 Qwen requests for 12 steps**. Each instruction specified all required choices. Local checks determined every action. No action depended on a planner reply. Planning can still incur charges.

- Task time runs from engine admission through the last verified page or inserted path. It includes any model wait that blocks an action. Browser startup, setting up windows, entering the instruction, authorizing the task and independent post-run checks are outside the clock. The MCP client used local Codex tool calls without an outer model turn.
- All work finished measures the later of task completion and the planner reply. On the two drags, planning finished 112.28 and 397.72 ms after the last verified path. Overlapping time counts once.
- Across all 12 steps, mean time fell from 766.48 to 544.63 ms. P95 rose from 1,453.07 to 1,636.40 ms. Nearest-rank P95 equals the slowest step in each of these small samples.
- The browser extension spent 5,966 ms of 6,002 ms handling and verifying the six new web actions. That includes navigation, rendering, polling and DOM checks. The two SwiftUI navigations each took over 1.3 seconds to begin receiving a response.

**Scope.** The comparison uses historical measurements from the same test setup. Two earlier Apple attempts with a different test keychain timed out before any DOM checks. They remain in the original logs. With the isolated test keychain, both earlier searches completed, giving four finishes across the six original attempts. This round also uses an event notification to wake the browser host. Network conditions changed between runs. One task per client and workflow cannot establish reliability or isolate the effect of a single change.

### Summarize your own model runs

From the repository root, pass [the summary script](../scripts/summarize_models.py) distinct terminal task reports from one mode. Use the actual task IDs from **Show local reports**.

~~~sh
runs="$HOME/Library/Application Support/ReflexLab Trial/runs"
python -m scripts.summarize_models "$runs/<first-task-id>.json" "$runs/<second-task-id>.json"
~~~

Keep the `planning` subfolder next to the task reports. The script counts failed and stopped attempts in the success denominator. It calculates step latency from verified outcomes. The planner rate uses tasks as its denominator. The script reports usable, failed and unknown planner outcomes separately from task success. The decision request rate uses planned steps. A separate field measures the share of verified steps that used a model. If a background result is missing, its completion time remains unknown. The script prints aggregate numbers and omits prompts, filenames and task IDs.

## 3D modeling

[3D explorer](sculta-explorer.html) · [Local decisions](sculta-local-decisions.md) · [Ten-feature designs](sculta-composition.md) · [Geometry planner](sculta-constraints.md) · [First transfer](sculta-transfer.md) · [Original tasks and scoring](sculta.md)

The composition suite froze the client before three new prompts were written. One of three ReflexLab tasks used Qwen. Both clients completed all three. See the [per-design P95 and model call](sculta-composition.md#where-the-time-went) for the one ReflexLab step over 178 ms.

The retest used identical prompts, starting solids, client order, workbench and audited checker. Each client submitted the three jobs again. For a planner-to-planner speed comparison, use the two designs that both ReflexLab versions finished.

The transfer suite reports the original decisions and the offline scoring audit separately. The common-task comparison includes only designs that both clients completed. An unsupported prompt counts against completion and has no completion time.

## Finder to TextEdit

See [takeover checks](drag-takeover.md), [similar names](drag-similar.md), [first drops](drag-first.md), [Rapid](drag-speed.md), [window checks](drag-focus.md), [three clients](drag-stability.md) and [ordered paths](ordered-drag.md). The earlier tests below required exact placement.

### Drag comparison after the fix

We repeated all nine first attempts on the merged revision `65b99cf` with the [original instructions and timing rules](#nine-first-attempts). The three clients received identical Chinese instructions within each group. The order of clients, order of files, window sizes, observer and 75-second limit stayed the same. Each attempt used new samples. All figures below are in milliseconds.

| Client | Completed | Verified steps | Mean full step | P95 full step | Mean task |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 3/3 | 9 | 1,638.243 | 1,740.921 | 4,914.730 |
| Codex MCP | 3/3 | 9 | 1,653.830 | 1,692.638 | 4,961.491 |
| Skydive | 0/3 | 0 | — | — | — |

Only completed tasks contribute to each client's timing. SwiftUI had a lower mean and MCP a lower observed P95. With nine steps per client, P95 is the maximum. Every verified step exceeded 178 ms.

| Attempt | First file | Client | Step 1 | Step 2 | Step 3 | Task | Stopped after |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Ocean | SwiftUI | 1,560.584 | 1,616.144 | 1,630.150 | 4,806.878 | — |
| 2 | Ocean | Skydive | — | — | — | — | 8,497.897 |
| 3 | Ocean | Codex MCP | 1,683.493 | 1,664.963 | 1,635.459 | 4,983.915 | — |
| 4 | Pine | Skydive | — | — | — | — | 19,148.393 |
| 5 | Pine | Codex MCP | 1,683.340 | 1,659.003 | 1,631.205 | 4,973.548 | — |
| 6 | Pine | SwiftUI | 1,740.921 | 1,613.865 | 1,611.066 | 4,965.852 | — |
| 7 | Coral | Codex MCP | 1,692.638 | 1,625.976 | 1,608.396 | 4,927.010 | — |
| 8 | Coral | SwiftUI | 1,727.526 | 1,601.548 | 1,642.386 | 4,971.460 | — |
| 9 | Coral | Skydive | — | — | — | — | 3,621.627 |

Skydive dragged the correct first file in each group. The observer required `Drop list\n<path>` and saw `Drop list<path>\n`. It stopped on that change, leaving no opportunity to recover. The three stop times describe that first edit. **No three-way speed comparison is possible.** All source files remained intact.

Recalculate from the [anonymous rows](data/desktop-drag-rematch.csv) with `python3 scripts/summarize_drag.py docs/data/desktop-drag-rematch.csv`. The `all_verified` field gives the times above. The `matched` field has zero observations.

### Nine first attempts

Three clients received the same Chinese instruction for each file order on one Mac. They used real Finder and TextEdit windows with fresh, disposable files. The first instruction translated to English reads as follows.

> In the Finder RL-Files window, drag Ocean.txt, Pine.txt and Coral.txt one by one to the end of the RL-List document in TextEdit on the right. Use only the mouse. Confirm each path appears before dragging the next file. Stop when done and leave other windows alone.

The next orders started with Pine and Coral respectively, rotating the same list. Client order rotated too. We used a dedicated SwiftUI build, a session-specific Codex MCP connection and the Skydive Mac app. ReflexLab used its local parser at normal pointer speed. See [how to prepare the workspace](desktop.md#drag-files-from-finder-into-textedit).

- Start just before pressing Run, invoking `reflexlab_drag` through Codex app-server, or pressing Return in Skydive. Exclude app launch, window preparation, prompt entry, Codex model deliberation, closing narration and cleanup.
- Read TextEdit's accessibility value with a 10 ms sleep between checks. End each step when exactly one more expected path appears after the original header and all preceding paths. A step includes everything since submission or the previous confirmation. End the task at confirmation three.
- Require intact source files, three correct changes in order and completion within 75 seconds. Stop on an unexpected edit or interruption. Keep the first result without retries. For ReflexLab also check the native drag receipt. Mouse events show window crossings but cannot identify who moved the pointer.
- Compute step latency on completed tasks. Compare speeds only within orders completed by all three clients. P95 uses nearest rank and equals the maximum for each sample here.

| Attempt | First file | Client | Paths verified | Task (ms) | Stopped after (ms) |
| ---: | --- | --- | ---: | ---: | ---: |
| 1 | Ocean | SwiftUI | 0 | — | 1,254.113 |
| 2 | Ocean | Skydive | 0 | — | 3,770.483 |
| 3 | Ocean | Codex MCP | 1 | — | 2,783.502 |
| 4 | Pine | Skydive | 0 | — | 3,434.802 |
| 5 | Pine | Codex MCP | 1 | — | 2,785.528 |
| 6 | Pine | SwiftUI | 2 | — | 4,433.414 |
| 7 | Coral | Codex MCP | 0 | — | 1,178.961 |
| 8 | Coral | SwiftUI | 2 | — | 4,512.162 |
| 9 | Coral | Skydive | 3 | 14,301.600 | — |

**No order yielded a matched comparison.** Skydive completed 1/3 tasks. Its three steps took 6,317.408, 4,257.124 and 3,727.068 ms, with a mean of 4,767.200 ms and P95 of 6,317.408 ms. On attempts 2 and 4 the first filename was correct, but the path appeared before the header's newline. The observer stopped each attempt on that change.

Both ReflexLab clients completed 0/3 tasks at revision `f5fcfd5`. Every failed receipt reported an interruption after pressing the mouse button. Partial progress appears in the [anonymous CSV](data/desktop-drag.csv). An early stop has no task duration and contributes no step times to the completed-task statistics. The CSV's `observed_ms` includes time up to the stop. Run this from the repository root to reproduce the first-attempt summary offline.

~~~sh
python3 scripts/summarize_drag.py docs/data/desktop-drag.csv
~~~

### Separate validation after the window-edge fix

A separate diagnostic reproduced an interruption at the edge of Finder. macOS returned the window itself, with no enclosing window attribute. The driver now accepts either of the two prepared windows directly or an element belonging to one of them. Other windows still block the drag. The original receipts do not establish the exact cause of every interruption.

Revision `6b84112` ran the same three instructions once per ReflexLab client with the same observer. All 18 paths matched, and all source files stayed intact. These six additional trials have no concurrent Skydive control and are excluded from the nine first attempts.

| Client | First file | Step 1 (ms) | Step 2 (ms) | Step 3 (ms) | Task (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| SwiftUI | Ocean | 1,536.116 | 1,593.868 | 1,638.285 | 4,768.269 |
| Codex MCP | Ocean | 1,695.684 | 1,653.441 | 1,666.451 | 5,015.576 |
| Codex MCP | Pine | 1,762.354 | 1,645.697 | 1,607.461 | 5,015.513 |
| SwiftUI | Pine | 1,692.398 | 1,636.523 | 1,626.202 | 4,955.123 |
| Codex MCP | Coral | 1,698.867 | 1,610.657 | 1,608.915 | 4,918.438 |
| SwiftUI | Coral | 1,709.615 | 1,633.622 | 1,639.441 | 4,982.678 |

| Client | Tasks | Mean step (ms) | P95 step (ms) | Mean task (ms) |
| --- | ---: | ---: | ---: | ---: |
| SwiftUI | 3/3 | 1,634.008 | 1,709.615 | 4,902.023 |
| Codex MCP | 3/3 | 1,661.059 | 1,762.354 | 4,983.176 |

All 18 steps exceeded 178 ms. This small sample covers one prepared drag workflow. It cannot establish a general speed ranking or long-run reliability.

## Native pointer comparison

All **18 cold starts** passed on the first attempt. Both ReflexLab clients finished sooner than Skydive in all six site and pass combinations. The quickest complete step took **736.9 ms**. No step hit 178 ms.

![Full step means of 1,470 ms for SwiftUI, 1,405 ms for Codex MCP and 4,880 ms for Skydive. Each client completed six cold tasks.](images/catalog-pointer.svg)

### What the pointer did

An isolated Mac build at `82e62c5` ran the [same Chinese instructions](#desktop-and-mcp-with-identical-instructions) through SwiftUI and a session-specific Codex MCP server. Both used the [native pointer](desktop.md#native-pointer-on-macos) at normal speed with speculative loading disabled. Skydive received each instruction in its Mac client. The three read-only tasks require search, filter and open. ReflexLab uses a constrained local parser. These results describe those tasks on one Mac.

The ReflexLab worker sent three native clicks per task. Receipts recorded **36 button presses and 36 releases**, with 701 movement events. Movement averaged 338.8 ms per step in SwiftUI and 328.6 ms in MCP. The browser handled scrolling, text entry and Enter. The Adafruit search control used the browser accessibility tree four times. The remaining 32 controls used DOM labels. None required OCR or a drag. The observer did not measure Skydive's input mechanism.

### Full steps and elapsed time

We repeated the [cold-start timing boundaries](#the-timing-boundaries), alternating client order twice per site. For every attempt the dedicated browser was fully closed before starting a fresh process and profile. The clock covered browser launch, landing, handoff and three full steps, with a 120 s limit and no retries. The clients were ready with the instruction staged before the clock started. MCP used direct tool invocation without a model turn. The clock stopped at the verified detail heading, before any closing narration.

A **full step** runs from submission or the last visible confirmation to the next visible confirmation. The first matching document request divides action time from page wait. An independent observer verified the search, filtered result and named detail in order. ReflexLab also had to produce three completed native click receipts. Every client had 18 individual steps and six task totals. At these sample sizes nearest-rank P95 is the maximum.

| Client | First attempt | Action mean / P95 (ms) | Mean page wait (ms) | Full step mean / P95 (ms) | Mean cold task | Cold task P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 6/6 | 556.5 / 1,096.0 | 913.8 | 1,470.3 / 3,142.0 | 9.598 s | 17.608 s |
| Codex MCP | 6/6 | 594.6 / 1,287.6 | 810.1 | 1,404.7 / 2,278.4 | 9.340 s | 15.312 s |
| Skydive | 6/6 | 4,065.2 / 15,622.1 | 814.3 | 4,879.5 / 16,665.1 | 20.395 s | 28.183 s |

| Site | Pass | Client order | SwiftUI (s) | Codex MCP (s) | Skydive (s) |
| --- | ---: | --- | ---: | ---: | ---: |
| Arduino | 1 | SwiftUI, Skydive, MCP | 13.514 | 13.138 | 28.183 |
| Adafruit | 1 | Skydive, MCP, SwiftUI | 7.261 | 8.070 | 18.398 |
| Project Gutenberg | 1 | MCP, SwiftUI, Skydive | 5.760 | 6.637 | 13.666 |
| Project Gutenberg | 2 | Skydive, SwiftUI, MCP | 5.602 | 5.550 | 14.568 |
| Adafruit | 2 | SwiftUI, MCP, Skydive | 7.845 | 7.333 | 20.604 |
| Arduino | 2 | MCP, Skydive, SwiftUI | 17.608 | 15.312 | 26.949 |

The primary result includes one acknowledged Skydive client prompt in the first Arduino pass. Removing that entire group for all three clients gives mean task times of **8.82 s**, **8.58 s** and **18.84 s**, respectively.

### Cost of visible movement and limits

The [previous adaptive run](#adaptive-catalog-waits) covered the same six groups. Mean full steps rose by 189.4 ms for SwiftUI and 143.5 ms for MCP. Mean action times rose while page waits fell. The runs used different loading strategies at different times, so the comparison cannot isolate cursor movement. Even the shortest ReflexLab page wait in this run took 388.9 ms.

No website verification challenge was observed. This run cannot show whether pointer speed affects the chance of a challenge. In a **separate offline fixture**, five drops reached the target. External input interrupted three drags and each released its button. A simulated verification page paused twice, including a resume attempt while the prompt was still present. No clicks occurred while paused. Travel over 450 screen points took 694 ms on Slow, 302 ms on Normal and 152 ms on Fast.

Recompute the timing table from the [anonymous intervals](data/catalog-pointer.csv) with Python 3.11 or newer. See the [offline gesture check](desktop.md#use-the-gesture-api) for local input testing.

~~~sh
python3 scripts/summarize_cold.py docs/data/catalog-pointer.csv
~~~

## Adaptive catalog waits

All three clients verified **6 of 6** cold tasks. Both ReflexLab entry points finished ahead of Skydive in every group. The fastest complete ReflexLab step took **398.7 ms**. None of the 54 steps reached 178 ms.

![Action and page intervals per step for SwiftUI, Codex MCP and Skydive.](images/catalog-readiness.svg)

We repeated the [same three Chinese requests](#desktop-and-mcp-with-identical-instructions) and [cold-start protocol](#the-timing-boundaries) twice per site. Each client went first, second and third twice. All 18 attempts counted, with a 120 s budget per attempt and no retries. A fresh Chrome for Testing process and profile started inside the clock. A common launcher opened only the landing page. The installed SwiftUI app and registered MCP client used an isolated build of the [adaptive worker](catalog.md#adaptive-waits) at `c3f67db`. MCP timing starts at direct tool invocation for the first action and excludes model deliberation. Skydive received the same request in its Mac app. This measures three constrained browsing tasks on one machine.

### Complete steps and cold tasks

Each step starts at instruction submission or the preceding independent page check. It includes the time to trigger the matching navigation and the wait for visible evidence. The observer required the rendered search with the right query, the filtered URL and visible named link, then the expected URL and visible main heading in order. Both ReflexLab clients also needed three verified receipts. Startup, the initial page and client handoff count toward the cold task total. P95 uses nearest rank on 18 individual steps per client, so it is the maximum here.

| Client | Verified | Action mean / P95 (ms) | Mean page wait (ms) | Full step mean / P95 (ms) | Mean cold task | Cold task P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 6/6 | 91.1 / 316.9 | 1,189.8 | 1,280.9 / 6,135.1 | 8.711 s | 15.748 s |
| Codex MCP | 6/6 | 97.3 / 369.4 | 1,163.8 | 1,261.2 / 5,766.0 | 7.553 s | 11.951 s |
| Skydive | 6/6 | 4,708.0 / 22,315.3 | 717.8 | 5,425.7 / 22,891.2 | 20.174 s | 33.115 s |

| Site | Pass | Client order | SwiftUI (s) | Codex MCP (s) | Skydive (s) |
| --- | ---: | --- | ---: | ---: | ---: |
| Arduino | 1 | SwiftUI, Skydive, MCP | 10.296 | 8.941 | 33.115 |
| Adafruit | 1 | Skydive, MCP, SwiftUI | 6.947 | 6.522 | 14.701 |
| Project Gutenberg | 1 | MCP, SwiftUI, Skydive | 9.984 | 4.609 | 16.389 |
| Project Gutenberg | 2 | Skydive, SwiftUI, MCP | 3.537 | 8.516 | 14.357 |
| Adafruit | 2 | SwiftUI, MCP, Skydive | 5.753 | 4.781 | 24.561 |
| Arduino | 2 | MCP, Skydive, SwiftUI | 15.748 | 11.951 | 17.923 |

The first Arduino group includes a Skydive client pause. Excluding that **entire group** as a sensitivity check gives mean cold times of 8.39 s for SwiftUI, 7.28 s for MCP and 17.59 s for Skydive. The main results retain that pause. All 74 observed top-level document responses returned HTTP 200. The observer detected no verification challenge. It did not inspect every background request or infer how Skydive moved the pointer.

### What changed during loading

- A DOM observer prompted 11 rechecks across seven ReflexLab tasks. In two tasks, three checks found the next control actionable before parsing ended. Normal query, filter and heading checks still applied.
- Four anonymous Adafruit item requests began before filter verification. Other searches had no qualifying early link. The browser reported no explicit cache delivery on the detail navigations. The requests show overlap, with no proof that a later navigation reused the response.
- The mean interval from the first matching navigation request to the last successful main-document response headers was 1,095.5 ms for SwiftUI and 1,034.4 ms for MCP. The remaining time to visible evidence averaged 94.3 and 129.4 ms. That remainder includes body transfer, script execution, layout and observer delay. The two largest ReflexLab waits occurred on Project Gutenberg. The browser reported 6,068 ms to first byte on one detail and 5,687 ms on one search.

Only four site and pass groups had complete results in both this run and the [previous primary run](#primary-cold-starts). Across those same groups, SwiftUI's mean action time fell from 95.7 to 69.7 ms and MCP's from 96.5 to 92.9 ms. **Mean full steps rose** from 872.7 to 1,375.7 ms and from 878.3 to 1,369.2 ms, respectively. The two versions ran at different times. Network variation and the small sample prevent attributing these changes to any one optimization.

Recalculate the [18 anonymous timing rows](data/catalog-readiness.csv) offline. Each step percentile uses the sum of action and page time for that step. Rounding the two intervals separately can change the last decimal place.

~~~sh
python3 scripts/summarize_cold.py docs/data/catalog-readiness.csv
~~~

## Cold browser comparison

How much time does a user spend waiting for the browser, each page and the client? We reused the [exact Chinese requests](#desktop-and-mcp-with-identical-instructions) from the open-page experiment on Arduino, Adafruit and Project Gutenberg. Each request instructs the client to work on the current test page. A shared launcher therefore opened the starting page and handed the request to the client. The clock started **before** launch. Choosing a browser or finding a site unaided falls outside this test.

![Timing components for 18 cold starts with four jointly verified groups.](images/cold-catalog.svg)

### The timing boundaries

We tested revision `acee19f` on the same Mac with Chrome for Testing 161.0.8219.4, US English locale and 1390 × 776 viewport for all clients. Each attempt started with zero dedicated browser processes and used a fresh temporary browser profile. The launcher closed the browser after each attempt. Operating system caches, DNS and network conditions could carry over between trials.

| Interval | Starts | Ends |
| --- | --- | --- |
| Start | The shared Playwright launcher is invoked | A new blank tab is ready |
| Landing | The blank tab is ready | The catalog fires DOMContentLoaded and an enabled search input is visible |
| Handoff | The landing page is ready | SwiftUI Run, the registered MCP tool invocation or Return in Skydive |
| Actions | Submission or the preceding page check | The next matching top-level document request |
| Next 3 pages | Each matching request | Independent evidence of the search page, filtered result link or final detail heading |

Each action includes any client processing, input, scheduling and pauses before the next request. It cannot isolate model reasoning. Page intervals include waiting for visible evidence. Background resources can finish later. The intervals partition elapsed time without adding overlapping network requests twice. For a total, add start, landing, handoff, all three actions and the three subsequent page waits.

The benchmark staged each instruction before launching Chrome. Once the site was ready, ReflexLab used its installed prepared-page worker, with the same observer as Skydive. MCP used the registered `reflexlab_shop` tool with the unmodified goal and no Codex model turn. The clock excludes client startup, drafting and final narration. Skydive stayed open between later trials after an initial client pause. The dedicated browser always closed between trials. ReflexLab parses a limited command grammar locally.

The external observer required the query, filtered URL with visible result link, and detail URL with visible heading in order. It sampled every 9 ms plus browser overhead, with a 120 s limit from browser launch. ReflexLab also required a completed three-step receipt. All clock starts count toward success, including failures before submission. Timing comparisons use only groups in which all three clients succeeded. P95 uses the nearest rank and equals the largest observation here.

### Primary cold starts

Two passes per site gave each client six attempts. All durations below are **seconds**. Four groups qualified for the timing comparison, including both Gutenberg passes and one pass per store.

| Client | Verified | Start | Landing | Next 3 pages | Actions | Handoff | Mean total | Total P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 5/6 | 0.430 | 2.651 | 2.331 | 0.287 | 0.057 | 5.756 | 8.229 |
| ReflexLab via Codex MCP | 6/6 | 0.413 | 3.791 | 2.345 | 0.290 | 0.026 | 6.865 | 16.004 |
| Skydive | 5/6 | 0.436 | 3.819 | 5.429 | 13.962 | 0.069 | 23.716 | 32.363 |

| Site | Pass | SwiftUI | Codex MCP | Skydive |
| --- | ---: | ---: | ---: | ---: |
| Arduino | 1 | Landing failed | 30.301 | 19.374 |
| Adafruit | 1 | 4.193 | 4.400 | Client paused |
| Project Gutenberg | 1 | 3.446 | 3.417 | 32.363 |
| Project Gutenberg | 2 | 6.166 | 3.197 | 22.514 |
| Adafruit | 2 | 5.182 | 4.841 | 12.474 |
| Arduino | 2 | 8.229 | 16.004 | 27.513 |

MCP finished first in three of the four matched groups. SwiftUI had the lowest overall mean. On the second Arduino pass, the MCP landing page took 10.75 s to load, compared with 4.21 s for SwiftUI. Page waits accounted for 86.6% of SwiftUI time and 89.4% of MCP time across the matched groups. Averages here describe the recorded runs. The sample is too small to rank long-term reliability.

The first Arduino start failed before the staged SwiftUI instruction could be submitted. A recorder error left only the blank-tab timestamp. A separate landing check returned HTTP 429. The first attempt's status code is unknown. We fixed the event logger, deferred the remaining Arduino trials and kept the failure in the denominator. The two other sites ran before the remaining Arduino trials. The timing rows are in planned order. Within each group the client order stayed fixed.

Skydive paused for confirmation during the first Adafruit attempt. That trial ended without a verified search. A pause during the first Gutenberg attempt was acknowledged while the page was open. Its measured time includes that pause and 12.27 s of waiting for the search page. Both records remain in the primary series.

### Separate cold-start check

We repeated each site once after the earlier interruptions cleared, rotating each client through each position. The launcher, task code, text and timing rules stayed the same. This series is reported separately. All values below are **seconds**.

| Client | Verified | Start | Landing | Next 3 pages | Actions | Handoff | Mean total | Total P95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab SwiftUI | 3/3 | 0.430 | 3.403 | 2.054 | 0.323 | 0.057 | 6.266 | 11.161 |
| ReflexLab via Codex MCP | 3/3 | 0.390 | 3.543 | 2.679 | 0.330 | 0.026 | 6.968 | 12.562 |
| Skydive | 3/3 | 0.411 | 3.663 | 2.237 | 9.103 | 0.066 | 15.481 | 19.273 |

| Site | Pass | SwiftUI | Codex MCP | Skydive |
| --- | ---: | ---: | ---: | ---: |
| Adafruit | 1 | 4.459 | 4.222 | 13.667 |
| Project Gutenberg | 1 | 3.177 | 4.121 | 13.502 |
| Arduino | 1 | 11.161 | 12.562 | 19.273 |

All clients passed. Both ReflexLab entry points finished ahead of Skydive on each site in this check. These observations do not support conclusions about arbitrary computer use.

### The 178 ms target

In the primary matched groups, SwiftUI averaged **95.7 ms** per action with **394.8 ms** P95. MCP averaged **96.5 ms** with **301.1 ms** P95. Each met the target on 10 of 12 actions. With the page wait included, SwiftUI averaged **872.7 ms** per step and MCP **878.3 ms**. No full step in either matched series met the target. Startup, landing and handoff are separate from these per-step metrics.

### Recalculate the cold browser results

Run this from the repository root with Python 3.11 or newer. The calculation is offline.

~~~sh
python3 scripts/summarize_cold.py
~~~

The [anonymous timing rows](data/cold-catalog.csv) contain intervals in milliseconds, rounded to the nearest microsecond. The [summary script](../scripts/summarize_cold.py) recomputes success counts, matched means, medians, nearest-rank P95s and step statistics for each series. Each group needs one row per client for a given series, site and round, including failures. The CSV records groups in planned order and clients in execution order within each group. Blank intervals are missing observations. The CSV omits client identifiers beyond the three labels, machine details, raw page events and account data. Minor rounding differences can arise when adding intervals.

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

The [original study notes](history.zh-CN.md) include failed attempts and experimental variants. These measurements predate the release check.

> [!IMPORTANT]
> **The two Qwen rows used DeepSeek V4.1 Flash 1214 for planning, Qwen `decision-model` for control selection and [Freefall](https://github.com/walidboulanouar/freefall) for native clicks.** ReflexLab supplied the tasks, integration, verification and timing. This configuration applies to these experiments only.

| Experiment | Tasks | Step mean (ms) | P95 (ms) |
| --- | ---: | ---: | ---: |
| Glance with MLX, 320 px | 20/20 | 519.62 | 1016.13 |
| Jev screenshot | 20/20 | 1080.75 | 1524.13 |
| Qwen screenshot | 20/20 | 394.75 | 744.00 |
| Qwen text and in-process AX | 20/20 | 158.08 | 175.66 |
| Cross-application AX | 20/20 | 160.15 | 202.98 |
| Bookstore streamed response, warm-up included | 4/4 | 1076.30 | 2980.44 |

Both Qwen runs used four three-step tasks, five repeats, seed 1729 and a 0.8 confidence threshold. Each verified 60/60 steps. The logs identify the planner by the `deepseek-flash` alias. [DeepSeek's change log](https://api-docs.deepseek.com/updates/) identifies the December 14 model as DeepSeek-V4.1-Flash-1214. The alias can change.

| Input | UI toolkit | Qwen requests | Live DeepSeek fallbacks | Steps ≤ 178 ms |
| --- | --- | ---: | ---: | ---: |
| Screenshot, 320 px | Tk | 60 | 7 | 0/60 |
| Text from the in-process accessibility tree | AppKit | 60 | 0 | 57/60 |

Both runs reused the same saved plans. The step clock includes live fallback and click verification. Initial planning is excluded. The UI toolkit changed along with the input, so these timings cannot isolate the effect of removing screenshots. The cloud CLI requests fresh plans. The desktop practice sample checks choices in memory. The [Alpha 2 live option](desktop-trial.md#authorize-one-live-task) includes any blocking model calls and the wait for a verified page or inserted path. On-demand planning can overlap the task. These clocks differ from the historical click benchmark.

The cross-application experiment is not a default public workload. This table has no external agent comparison.
