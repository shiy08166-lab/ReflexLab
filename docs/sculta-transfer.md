# Can the same planner handle three new designs?

**Historical result.** See the [geometry planner retest](sculta-constraints.md) for the next run of these exact prompts.

**Skydive completed all three designs. ReflexLab completed two.** The two clients exported identical files for a manifold and a saddle. On the flange, Skydive placed four bolt holes from a diameter and two axes. ReflexLab could parse the base, recess and center bore, but the layout instruction fell outside its grammar. It stopped before editing.

These are [Sculta Studio](sculta.md) tasks on one Mac. The planner, local button ranker, browser controls and geometry engine are unchanged from the first round. We wrote new briefs after freezing the client. The first two compose familiar English sentences into longer jobs. The third gives a geometric constraint. We knew the existing grammar when designing the tasks, so this is a targeted test of its limits. It offers no estimate of success on arbitrary 3D software or OSWorld.

## Six first submissions

Times are milliseconds from submission to completed export. Each preview comes from a measured export. The flange is Skydive's output. The table shows the [offline audit](#why-the-saddle-score-changed) of the original attempts.

| Preview | Design | ReflexLab | Skydive | Steps per finish | What changed |
| :---: | --- | ---: | ---: | ---: | --- |
| ![Manifold](images/sculta-manifold.png) | Manifold | **444.171** | 19,868.172 | 7 | Cut two unequal pockets in existing stock, then drill four holes through three thicknesses. |
| ![Saddle](images/sculta-saddle.png) | Saddle | **429.635** | 20,361.634 | 8 | Combine unequal pads, a recess and three bores, including a fractional offset. |
| ![Skydive flange](images/sculta-flange.png) | Flange | Stopped | **20,213.916** | 8 | Derive four bolt positions from a 72 mm pitch diameter. |

ReflexLab stopped after **1.468 ms** on the flange with `unsupported_instruction`. It made zero edits and no export. This observation counts as a failed attempt. Its completion time and step durations are empty. The two common designs had byte-identical STL, PNG and Sculta source files across clients.

### Timing on the same two completed designs

| Client | Steps | Mean step | P95 step | Mean task | Median task | P95 task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 15 | 58.254 | 75.223 | 436.903 | 436.903 | 444.171 |
| Skydive | 15 | 2,681.987 | 4,991.225 | 20,114.903 | 20,114.903 | 20,361.634 |

The ratio of mean task times is **46.04×** (Skydive divided by ReflexLab) on the manifold and saddle only. Every measured ReflexLab step on those designs took under 178 ms. Both whole jobs exceeded 178 ms. Including browser and session setup, client launch and prompt staging raises the paired means to approximately 1.84 s and 30.42 s. The harness waits for focus and types the Skydive prompt before submission.

### All successful tasks for each client

| Client | First submissions | Verified steps | Mean step | P95 step | Mean task | Median task | P95 task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 2/3 (66.7%) | 15 | 58.254 | 75.223 | 436.903 | 436.903 | 444.171 |
| Skydive | 3/3 (100%) | 23 | 2,627.988 | 3,866.025 | 20,147.907 | 20,213.916 | 20,361.634 |

The two rows above cover different designs. Use the paired table for a direct comparison. P95 uses the nearest rank. With 15 steps it is the maximum, with 23 steps it is the second highest. A single run per client and part cannot establish stable tail latency.

## Why the saddle score changed

The locked grader counted distinct floating-point Z values before testing heights. Both saddle exports had bottom faces at about `1.78e-15` and `3.55e-15` mm. It counted six levels where the part has five and stopped before testing the cross sections.

| Scoring pass | ReflexLab | Skydive | Affected exports |
| --- | ---: | ---: | --- |
| As recorded | 1/3 | 2/3 | Both saddles failed the level count |
| Offline audit | 2/3 | 3/3 | Both saddles passed the full geometry check |

The [height check](../scripts/sculta_tasks.py) now groups levels within `1e-9` mm of the first height in each group. It keeps raw coordinates and uses the same 0.02 mm height and bounds tolerances, 0.15% volume tolerance, topology checks, material samples and PNG checks. We applied it to all six saved attempts without changing a prompt, mesh, event or timestamp. All three positive and ten negative controls kept their original outcomes, including a 1 mm drain shift and a 45° bolt pattern rotation.

The five exported solids passed re-import in Sculta. Each was one watertight component. The independent checker found zero mismatches across 73,458 material samples per manifold, 94,515 per saddle and 63,465 on the flange. The four 8 mm bolt holes were centered at (±36, 0) and (0, ±36) mm around the 20 mm bore. The [CSV](data/sculta-transfer.csv) preserves both outcomes, elapsed time to stop or export, and step times recovered from the original event boundaries. Grading time in that file is from the first pass.

## Method

- Each client received the same English text for each design. Starting browser screenshots matched within every pair. Each submission used a separate Chrome for Testing profile, the same 1420 × 769 CSS viewport and a fresh Codex app-server session connected to Sculta MCP.
- Order was ReflexLab then Skydive for the manifold, Skydive then ReflexLab for the saddle, and ReflexLab then Skydive for the flange. We allowed corrections before the first export, with a 150 s limit. There were no retries, operator edits or follow-up prompts.
- The timer starts at local planner handoff or immediately before Return in Skydive. A step ends at feature application, undo or export completion. The first step includes planning. Subsequent steps include all intervening waits, control selection, entry, rendering and MCP calls. Grading and cleanup are separate.
- ReflexLab uses [local rules](../reflexlab/modeling.py) and DOM controls. Skydive interprets the text through its desktop interface. No cloud planning call or Codex model turn was added to ReflexLab. This difference in input mechanisms matters when interpreting times.
- The client baseline was `2e47548`, the frozen suite was `f7606b2`, and the scoring correction was `2746c28`. We used Sculta 0.5.1, Skydive 26.1222.1002638, Codex CLI 0.180.0-alpha.5.1 and Chrome for Testing 161.0.8219.4.

## Verbatim prompts

### Manifold

> Use only the visible controls of Sculta Studio in Chrome for Testing. Keep the existing 112 x 68 x 16 mm rectangular base. Cut a rectangular pocket 38 x 44 mm, 9 mm deep, at X -26, Y 0. Cut a rectangular pocket 34 x 40 mm, 6 mm deep, at X 26, Y 0. Drill a through hole 8 mm in diameter at X -35, Y 11. Drill a through hole 6 mm in diameter at X 33, Y -9. Drill a through hole 5 mm in diameter at X 0, Y 22. Drill a through hole 5 mm in diameter at X 0, Y -22. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Saddle

> Use only the visible controls of Sculta Studio in Chrome for Testing. Make a rectangular base 108 x 62 x 9 mm. Add a raised pad 24 x 34 x 12 mm at X -32, Y 6. Drill a through hole 10 mm in diameter at the center of the pad. Add a raised pad 30 x 26 x 7 mm at X 30, Y -7. Drill a through hole 8 mm in diameter at X 30, Y -7. Cut a rectangular pocket 22 x 42 mm, 5 mm deep, at the center. Drill a through hole 6.5 mm in diameter at X 0, Y 12.5. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

### Flange

> Use only the visible controls of Sculta Studio in Chrome for Testing. Create a round base 100 mm in diameter and 12 mm thick. Cut a rectangular pocket 36 x 36 mm, 4 mm deep, at the center. Drill a through hole 20 mm in diameter at the center. Add four 8 mm diameter through holes on a 72 mm diameter bolt circle centered on the base, one on each of the positive and negative X and Y axes. Click Export STL + PNG once, then stop. No scripts, other tabs or apps.

## Reproduce the tasks

Follow the [Sculta setup](sculta.md#run-it-locally). Add `--suite transfer` to select the [new tasks](../scripts/sculta_transfer.py). Omitting the flag keeps the original three.

~~~sh
python3 -m scripts.sculta_bench --suite transfer --server "$(command -v sculta-mcp)" --output outputs/transfer-01
~~~

Use a new output directory each time. For Codex transport, use `--codex` in place of `--server …` and choose a directory under the configured MCP root. Add `--manual` to operate the visible workbench yourself. The public runner reuses one browser and transport across fresh contexts. The command above runs locally. To reproduce the earlier planner and audited grader, use revision `63577ee`. That version stops on the flange. The geometry planner can solve it. The CLI writes all three JSON files and the summary before returning exit code 1 for an incomplete suite.

The [offline tests](../tests/test_sculta_transfer.py) check timing, numeric noise, error handling and material placement. The [results test](../tests/test_sculta_transfer_results.py) recalculates the published tables from the CSV without requiring a browser.
