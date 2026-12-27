# Three new Sculta designs with a frozen planner

**Historical result at the original planner freeze.** The [local decision retest](sculta-local-decisions.md) used the same instructions.

**Both clients completed all three first submissions.** ReflexLab met the pooled 178 ms mean and P95 targets. Its first step on the sensor plate exceeded the target. The decision model helped on that task alone. The full sequence of edits, including a correction by Skydive, is reflected in the [six timing records](data/sculta-composition.csv).

| Sensor plate | Diagonal rail | Offset carousel |
| :---: | :---: | :---: |
| ![Recess, offset drains and a six-hole grid](images/sculta-sensor.png) | ![Three pads along a diagonal with different bore diameters](images/sculta-rail.png) | ![Five pockets around an offset hub](images/sculta-carousel.png) |
| Derive grid pitch from edge offsets | Interpolate pad centers and resolve ordinal references | Convert a radius and start angle into five pocket centers |

Each part uses the workbench limit of ten features including the base. The sensor plate starts with one existing feature. A new feature, an undo or an export counts as a step. Both clients committed 10, 11 and 11 steps respectively. The grader requires the specified solid and preview, regardless of the order of the edits.

## Where the time went

All times below are milliseconds. Each row covers one first submission. The timer starts at the local planner handoff or immediately before Return in Skydive. It stops when the first export completes. Each step spans the full interval since the previous completed action, including decisions, interaction, retries within a submission, rendering and MCP calls.

| Task | Client | Steps | Mean step | P95 step | Complete task |
| --- | --- | ---: | ---: | ---: | ---: |
| Sensor plate | ReflexLab | 10 | 100.824 | 316.089 | 1,008.240 |
| Sensor plate | Skydive | 10 | 3,094.475 | 4,664.708 | 30,944.750 |
| Diagonal rail | Skydive | 11 | 2,340.253 | 3,475.226 | 25,742.788 |
| Diagonal rail | ReflexLab | 11 | 49.618 | 51.092 | 545.803 |
| Offset carousel | ReflexLab | 11 | 49.092 | 57.971 | 540.008 |
| Offset carousel | Skydive | 11 | 3,904.865 | 6,007.583 | 42,953.520 |

| Client | Passed | Mean step | P95 step | Slowest step | Steps ≤ 178 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | 65.439 | 150.371 | 316.089 | 31/32 |
| Skydive | 3/3 | 3,113.783 | 5,998.549 | 6,007.583 | 0/32 |

The pooled mean uses all 32 completed steps per client. Nearest-rank P95 selects the 31st smallest step. On one design with 10 or 11 steps, P95 selects the slowest step. **The sensor plate alone missed the ReflexLab P95 target.** A single slow call still affects the pooled mean even when it sits above P95.

| Client | Mean task | Median task | All three tasks | Mean including setup and staging |
| --- | ---: | ---: | ---: | ---: |
| ReflexLab | 698.017 | 545.803 | 2,094.051 | 1,903.161 |
| Skydive | 33,213.686 | 30,944.750 | 99,641.058 | 43,233.517 |

The ratio of mean task durations was **47.58×** (Skydive divided by ReflexLab). Setup includes a fresh browser and Codex app-server session. Staging includes deliberate focus and input delays. Both are separate from the submission-to-export metric. Post-export grading and cleanup are also separate. Every complete task took more than 178 ms.

### Decisions and corrections

| ReflexLab task | Planning | Solver within planning | Qwen calls | Qwen time within planning |
| --- | ---: | ---: | ---: | ---: |
| Sensor plate | 240.776 | 4.499 | 1 | 234.355 |
| Diagonal rail | 0.459 | 0.175 | 0 | — |
| Offset carousel | 0.469 | 0.283 | 0 | — |

Qwen intervened on **1/3 tasks (33.3%)**. This counts any ReflexLab submission that attempted at least one call, including a call ending in a stop. The word “depression” left the feature type unresolved. Qwen selected a pocket on the only call. The planner retained the locally specified dimensions and location. That call is inside the 316.089 ms first step. We cannot observe Skydive's internal model routing.

On the carousel, the workbench rejected one Skydive edit 14,457.466 ms after submission. Skydive corrected it without another prompt. The fourth committed step spans 11,178.703–17,177.252 ms and includes the rejected edit. Three ReflexLab submissions and two Skydive submissions finished with zero rejected edits. All six passed on the first export.

## How the suite was held out

1. Freeze the merged client at `60aca0c` before writing the three instructions. Record 51 source and configuration hashes, including the full planner, geometry code, workbench, timing code and base checker. All matched at run time.
2. Add only the [new task definitions and outcome checks](../scripts/sculta_composition.py) in `e4c1a71`. Validate the checker with independent Sculta solids. Neither competing client received the new prompts before its first submission.
3. Lock all prompts, starting solids, versions, scoring rules, a 150 s timeout per task and the alternating first-client order before the run. Start each pair with byte-identical screenshots and the same UTF-8 prompt. Permit self-correction until the first export. Count every submitted failure against completion.
4. After scoring, expose the suite in the public CLI and report decision usage. The planner, solver, workbench and timed execution path are unchanged.

These are new compositions within a known set of operations. The authors knew the existing grammar and workbench limits. ReflexLab used local English planning and DOM controls, while Skydive used the desktop UI. One run per design on one Mac cannot establish repeatability or generalize to other CAD tools or OSWorld. The [previous run](sculta-constraints.md) used different designs, so differences across suites cannot isolate a speed change.

## Outcome checks

The [existing mesh and PNG checks](sculta.md#how-scoring-works) test topology, component count, bore count, bounds, heights, volume, sampled material and preview integrity. A preflight control exposed a gap in the 1 mm material grid. Shifting a pocket by 0.25 mm left those samples unchanged.

Before either client ran, we added the same extra check to both. At 13%, 50% and 87% of each height interval, it evaluates the absolute signed material margin at the ends and midpoint of every mesh section segment. The limit is 0.02 mm. All 18 control cases behaved as expected, including rejection of 0.03 and 0.25 mm offsets and acceptance of a 0.01 mm offset. The original verdict is retained as `baseline_pass`. Both checks passed for every submitted part.

| Design | Material samples | Boundary samples | Max residual (mm) | Through holes |
| --- | ---: | ---: | ---: | ---: |
| Sensor plate | 79,212 | 24,408 | 0.002142 | 8 |
| Diagonal rail | 125,724 | 21,168 | 0.003211 | 5 |
| Offset carousel | 156,255 | 12,672 | 0.004836 | 3 |

Sample counts are per export. All six meshes were watertight on independent Sculta re-import. Bore positions, diameters and material thicknesses matched. Each pair had identical STL, PNG and Sculta source bytes. Hash equality is an observation, never a requirement for credit. Sampling can miss defects between sections.

## Verbatim prompts

### Sensor plate

> Use only the visible controls of Sculta Studio in Chrome for Testing. Keep the existing 136 x 92 x 12 mm rectangular base. Machine a rectangular depression 82 x 24 mm, 5 mm deep, at the center. Drill two 8 mm through holes in a line from (-28, -5) to (28, 5). Arrange six 6 mm through holes in a 3 x 2 grid with centers 13 mm from each edge. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Diagonal rail

> Use only the visible controls of Sculta Studio in Chrome for Testing. Make a rectangular base 154 x 86 x 10 mm. Place three raised pads 24 x 24 x 8 mm in a line from (-46, -18) to (42, 18). Drill a 6 mm through hole at the center of the first pad. Drill a 9 mm through hole at the center of the second pad. Drill a 12 mm through hole at the center of the third pad. Cut a rectangular pocket 26 x 18 mm, 6 mm deep, at X -44, Y 23. Drill an 8 mm through hole at the center of the pocket. Drill a 5 mm through hole at X 48, Y -22. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Offset carousel

> Use only the visible controls of Sculta Studio in Chrome for Testing. Build a 148 x 112 x 14 mm plate. Add a raised pad 20 x 20 x 10 mm at (-10, 4). Drill a 10 mm through hole at the center of the pad. Place five rectangular pockets 18 x 14 x 6 mm evenly spaced around a ring with radius 35 mm centered at (-10, 4), starting at 30 degrees. Drill two 7 mm through holes in a line from (54, -36) to (54, 36). Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

## Run the suite

Follow the [Sculta and Codex setup](sculta.md#run-it-locally) and choose a new folder under the registered MCP root. Use Python 3.11 or newer. The measured configuration used Sculta 0.5.1, Codex CLI 0.180.0-alpha.5.1, Chrome for Testing 161.0.8219.4 and Skydive 26.1222.1002638.

~~~sh
python3 -m pip install -e '.[web,cloud]'
python3 -m scripts.sculta_bench --suite composition --decision --codex --show --output outputs/sculta-workspace/composition-01
~~~

The optional [decision path](sculta-constraints.md#when-the-decision-model-runs) requires `QWEN_API_KEY` in the environment when an unresolved feature term has a locally valid interpretation. Omit `--decision` for offline planning. At revision `73cb0ce` the sensor plate stops on the unknown term in that mode. The newer planner resolves it locally. A stop is recorded and the suite still attempts the remaining tasks. Use a different output folder with `--manual` and omit `--decision` for a separate manual run.

The public CLI uses fresh page contexts in a shared browser. The measured harness started a separate browser and transport per submission. The CLI never operates a Skydive account. To verify the public results offline using only Python, run `python3 -m unittest discover -s tests -p 'test_sculta_composition*.py'`. The CSV includes ordered durations and export hashes. Raw desktop traces remain local.
