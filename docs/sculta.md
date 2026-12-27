# Three 3D tasks with Sculta

**ReflexLab and Skydive both completed all three first submissions.** Each pair produced identical STL and PNG bytes. ReflexLab finished first on all three, using a small English grammar written for this interface.

This experiment borrows the idea of a prepared environment and output-based checks from [OSWorld](https://github.com/xlang-ai/OSWorld). We wrote three new tasks for a local browser workbench called Sculta Studio. It is a ReflexLab fixture powered by [Sculta](https://github.com/wrong-nebula/sculta). These measurements do not constitute an OSWorld score or a Blender comparison.

The [follow-up on three new designs](sculta-transfer.md) kept this planner unchanged and added a bolt-circle layout that requires deriving coordinates. The [geometry planner retest](sculta-constraints.md) revisits all three with a general layout solver.

## Results

All times are milliseconds. The clock runs from prompt submission to the first completed export. There was one submission per client and task. There were no retries, mid-task approvals or operator corrections.

| Client | First submissions | Mean task | Median task | P95 task | Mean step | P95 step |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | 205.740 | 186.370 | 262.822 | 56.111 | 76.518 |
| Skydive | 3/3 | 9,352.015 | 7,880.289 | 12,411.013 | 2,550.550 | 4,711.711 |

| Export | Task | ReflexLab | Skydive | Triangles | Material probes per model |
| :---: | --- | ---: | ---: | ---: | ---: |
| ![Spacer](images/sculta-spacer.png) | Spacer | 186.370 | 7,764.744 | 768 | 21,042 |
| ![Tray](images/sculta-tray.png) | Recessed tray | 168.029 | 7,880.289 | 418 | 42,168 |
| ![Mount](images/sculta-mount.png) | Offset mount | 262.822 | 12,411.013 | 812 | 42,153 |

A step ends when a feature, undo or export completes in the workbench. The first step includes planning. Later steps include all waiting and corrections since the previous step. The three tasks took 3, 3 and 5 steps for each client. With only 11 steps and three tasks per client, each nearest-rank P95 is the maximum. Every observed ReflexLab step was under the project's 178 ms threshold. Two of its three **whole tasks** exceeded 178 ms.

The ratio of mean task times is **45.46×** (Skydive divided by ReflexLab). ReflexLab knew the grammar, ranked visible buttons locally and used DOM controls. Skydive interpreted the same text through its desktop interface. Neither client received the other client's solution. Both used the same modeling backend. These results cannot predict performance on arbitrary prompts, unfamiliar editors or a large benchmark.

## Timing boundaries

We ran ReflexLab first and Skydive second for each task on one Apple Silicon Mac. Each attempt started with a fresh browser profile and an ephemeral Codex app-server session. The three pairs had matching initial and final browser screenshots at the same 1420 × 769 CSS viewport. The tray began with a locked base. The other two tasks began empty.

- ReflexLab timing starts immediately before calling the local planner. The [planner](../reflexlab/modeling.py) takes the English prompt and visible stock. It uses the existing local ranker and browser locator. All observed button choices used the DOM. No Codex model turn or cloud planning call was made by ReflexLab.
- Skydive timing starts immediately before sending Return in the Skydive app. It includes its own planning and interaction time. The harness verified the staged text before submission and supplied no answers or actions during the task.
- Both clocks stop at the workbench's first successful return from writing the export, including rendering, filesystem work and the Sculta MCP round trip. We graded the saved files separately. A bad first export counts as a failure. A task has 150 seconds, and corrections before export are allowed.

| Mean time per task | ReflexLab | Skydive |
| --- | ---: | ---: |
| Browser, session and starting state | 1,262.099 | 1,136.068 |
| Input staging, including Skydive launch and typing | 0.436 | 7,462.934 |
| Timed task | 205.740 | 9,352.015 |
| Setup + staging + timed task | 1,468.275 | 17,951.018 |
| Within the timed task, workbench render and export calls | 9.013 | 19.614 |
| Independent grading after export | 17.108 | 31.360 |

Staging includes deliberate focus and typing delays. The combined row depends on the harness. Cleanup and post-export narration are excluded. The render and export row overlaps the timed task. Its size illustrates why the task ratio says little about Sculta's own speed.

## Instructions

Both clients received each of the following prompts verbatim. Each feature accepts dimensions in the order shown by the workbench, separated by commas or spaces. X and Y are offsets from the center of the base. All STL coordinates are interpreted as millimeters.

### Spacer

> Use only the visible controls of Sculta Studio in Chrome for Testing. Create a round base 68 mm in diameter and 10 mm thick. Drill a through hole 24 mm in diameter at the center. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Recessed tray

> Use only the visible controls of Sculta Studio in Chrome for Testing. Keep the existing 96 x 64 x 12 mm rectangular base. Cut a rectangular pocket 72 x 40 mm, 8 mm deep, at the center. Drill a through hole 10 mm in diameter at X 18, Y -6. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Offset mount

> Use only the visible controls of Sculta Studio in Chrome for Testing. Make a rectangular base 90 x 54 x 8 mm. Add a raised pad 36 x 28 x 14 mm at X -18, Y 4. Drill a through hole 12 mm in diameter at the center of the pad. Drill a through hole 8 mm in diameter at X 28, Y 0. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

## How scoring works

The [checker](../scripts/sculta_tasks.py) reads binary STL triangles and the actual 640 × 640 PNG. It does not rely on button labels, a client's success report or a reference file hash. The checks include directed edge pairing, connectedness, Euler characteristic, positive volume, bounding extents and the heights of horizontal surfaces. The height and bounding tolerances are 0.02 mm and the relative volume tolerance is 0.15%.

For each height band it takes three horizontal sections, at 13%, 50% and 87% of the band height. At points on an offset 1 mm grid it tests solid versus empty space against an independently specified shape. It skips points within 0.035 mm of a reference edge to allow for 96-sided cylinders. This finite grid can miss small deviations. The PNG check verifies dimensions, structure, checksums and nontrivial image data. It does not grade appearance.

Before timing, the checker accepted three independently constructed solids and rejected six controls. Those included a shifted hole, a mirrored pad, a shallow pocket, a missing bore, an eccentric spacer and a truncated preview. After the runs, reimporting each STL into Sculta confirmed one watertight component per model, including two distinct through holes in the mount. Matching output hashes were an additional observation.

## Run it locally

Use Python 3.11 or newer. Get the CLI and MCP server from [Sculta v0.5.1](https://github.com/wrong-nebula/sculta/releases/tag/v0.5.1), verify the archive against its published checksum and put the executables on your PATH. Sculta is a separate [GPL-3.0-or-later project](https://github.com/wrong-nebula/sculta/blob/v0.5.1/LICENSE). No Sculta binaries are included in ReflexLab.

From the repository root, install the browser extra and run the local client. Each output directory must be new. The direct transport starts a new MCP process per build. It is useful for checking the workflow without Codex.

~~~sh
python3 -m pip install -e '.[web]'
python3 -m playwright install chromium
python3 -m scripts.sculta_bench --server "$(command -v sculta-mcp)" --output outputs/sculta-direct
~~~

To use the Codex transport, register the server once in Codex CLI. Skip the registration command if you already have a server named `sculta` and use an output folder under its configured root. This route requires a Codex CLI with the experimental app-server MCP methods. The measured run used CLI 0.180.0-alpha.5.1, Chrome for Testing 161.0.8219.4 and Skydive 26.1222.1002638.

~~~sh
mkdir -p outputs/sculta-workspace
codex mcp add sculta -- "$(command -v sculta-mcp)" --root "$PWD/outputs/sculta-workspace"
python3 -m scripts.sculta_bench --codex --show --output outputs/sculta-workspace/run-01
~~~

The studio is served entirely in the test browser by Playwright request interception. The fixture has no listening network port. Use `--browser` for an existing Chrome for Testing executable. Add `--manual` and choose a fresh output folder to operate the same interface yourself. The runner prints each prompt, waits for Return, then starts the timer. The public runner does not automate a third-party account or consume Skydive quota.

The public CLI reuses its transport and browser across three fresh page contexts. The measured Mac harness launched a separate session and browser for every first submission. Both paths use the same workbench, prompts, parser and grading functions. The [anonymized records](data/sculta-modeling.csv) list the timings, ordered step durations and export digests. Raw desktop reports stay local.
