# Sculta retest with a geometry planner

The [next three designs](sculta-composition.md) tested this same planner with new instructions and a model-assisted step.

**ReflexLab recovered the third design. Both clients completed all three first submissions.** On the first run, ReflexLab could drill a hole at a given point but could not derive a set of points from a bolt circle. The new planner separates the feature from its placement. It computes a set of centers and sends each feature to the same visible controls as before.

This is a retest of the [three known prompts](sculta-transfer.md#verbatim-prompts) on a prepared browser workbench. The planner was developed with knowledge of the previous failure. These numbers apply to these designs on one Mac. They do not estimate performance on unseen CAD editors or OSWorld.

## Paired results

All times are milliseconds. Each client received the same English instruction and an independent starting state for each design. The first client alternated by design, beginning with ReflexLab. The [six anonymous records](data/sculta-constraints.csv) contain the step durations in chronological order.

| Design | Steps per client | ReflexLab task | Skydive task | ReflexLab planning | Solver within planning | Qwen calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Manifold | 7 | 483.400 | 16,949.986 | 1.846 | 0.147 | 0 |
| Saddle | 8 | 415.593 | 22,629.908 | 0.535 | 0.262 | 0 |
| Flange | 8 | 474.543 | 28,142.827 | 0.804 | 0.430 | 0 |

| Client | Success | Steps | Mean step | P95 step | Slowest step | Steps ≤ 178 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | 23 | 59.719 | 83.981 | 85.523 | 23/23 |
| Skydive | 3/3 | 23 | 2,944.466 | 4,923.513 | 11,403.432 | 0/23 |

| Client | Mean task | Median task | P95 task | Total for three | Mean with setup and staging |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 457.845 | 474.543 | 483.400 | 1,373.536 | 1,817.970 |
| Skydive | 22,574.240 | 22,629.908 | 28,142.827 | 67,722.721 | 32,637.152 |

The ratio of mean task times, Skydive divided by ReflexLab, was **49.31×** in this run. ReflexLab used a bounded local planner and DOM controls. Skydive interpreted the same text through its desktop interface. The 178 ms target applies to complete **steps**. Every whole design took longer. P95 is the 22nd of 23 sorted steps and the maximum of three task times. With one observation per client per design, a slower first action can dominate a result.

### What changed since the previous run?

The [audited first run](sculta-transfer.md#why-the-saddle-score-changed) had two common finishes. On that same subset, the primary gain in the new version is coverage across the suite. The two previously solved designs took slightly longer on average.

| ReflexLab on the manifold and saddle | Mean step | P95 step | Mean task |
| --- | ---: | ---: | ---: |
| Previous planner | 58.254 | 75.223 | 436.903 |
| Geometry planner | 59.933 | 83.981 | 449.496 |

The previous planner stopped before editing the flange. Its 1.468 ms stop time is excluded from completion statistics. The new version produced five through holes, including a center bore, in a single submission.

## What was measured

Both clients used fresh Chrome for Testing profiles and independent Codex app-server sessions with Sculta MCP. The task definitions, first-client order, viewport, starting screenshots, timeout of 150 seconds and timing boundaries matched the previous run. The [task file](../scripts/sculta_transfer.py), [workbench](../reflexlab/studio.html), [Sculta bridge](../reflexlab/sculta.py) and [audited scorer](../scripts/sculta_tasks.py) were unchanged from revision `63577ee`. The measured planner was frozen at `61fd5f0`.

- **Start** immediately before local planner handoff or pressing Return in Skydive. **Stop** on the first completed export. Setup, input staging, grading and cleanup are separate. Staging includes deliberate focus and typing delays.
- **Step** ends when a feature, undo or export finishes. The first step includes planning. Each later step includes all interaction, waiting, rendering and MCP time since the previous step. The per-task planner and solver columns overlap these times. No follow-up prompts, user edits or retries occurred.
- **Verification** uses the [same mesh, material and preview checks](sculta.md#how-scoring-works) with the coplanar height correction from the previous audit. Each of the six STL files also passed a separate Sculta re-import with the expected bore centers, diameters and material thicknesses. All three preview pairs matched byte for byte.
- **Order matters for file hashes.** The manifold and saddle exports were identical across clients. On the flange, ReflexLab drilled in angular order and Skydive worked by axis. They produced the same set of 1,179 vertices, dimensions and volume, with different triangulation and STL bytes. The checker found zero mismatches in 63,465 material samples per flange.

The software versions were Sculta 0.5.1, Chrome for Testing 161.0.8219.4, Skydive 26.1222.1002638 and Codex CLI 0.180.0-alpha.5.1.

## Try your own design

Run the planner from the repository root with Python 3.11 or newer. This command prints the plan as JSON and leaves the editor untouched.

~~~sh
python3 -m scripts.sculta_plan 'Build a 120 x 80 x 8 mm plate. Arrange six 5 mm holes in a 3 x 2 grid with centers 9 mm from each edge.'
~~~

The solver finds X coordinates of −51, 0 and 51 mm, crossed with Y coordinates of −31 and 31 mm. Add `--source` to print only Sculta-Pipe source. To start from an existing rectangular base, pass `--stock 120 80 8` and begin the instruction with “Keep the existing 120 x 80 x 8 mm plate.” The command generates the full source, including that base.

The [English parser](../reflexlab/model_language.py) recognizes a bounded set of instructions in millimeters. The [placement parser](../reflexlab/model_layout.py) supplies constraints to a [geometry solver](../reflexlab/model_geometry.py) that knows only feature shapes, stock and layout parameters. No design identifier, task list or expected export enters the planner.

- Start with one box or round base. Add rectangular pads, cut pockets and drill through holes. The workbench accepts up to ten features including the base.
- Place features at a point, along a line, on a grid or around a circle. Use a pair of endpoints, pitch, edge offsets, a radius or a diameter as appropriate. Angles start on +X and increase counterclockwise. A previous feature can anchor a later one.
- Centers are rounded to 0.01 mm before validation. The planner checks the full sequence before touching the browser. It stops on missing dimensions, invalid patterns, conflicting operations and features that cross the stock boundary. This covers planar layouts on a single solid. Arbitrary sketches and free-form surfaces are outside its scope.

The [generated tests](../tests/test_model_planning.py) exercise 288 circular layouts across three feature types, two to nine copies, three radii and four starting angles, with an offset center. The largest measured center error was 0.00687 mm. Four additional non-benchmark designs were built and re-imported using Sculta. These checks are separate from the six timed submissions.

## When the decision model runs

Local planning is the default. With `--decision`, if a feature term is unknown but its dimensions and placement have valid interpretations, the client sends that clause and a list of allowed operations to Qwen. The model can choose one or stop. It cannot supply coordinates or code. A confidence below 0.8, an invalid choice or a provider error stops the plan. Keep private text out of instructions when using this option.

In a separate parser-only check, “Machine a shallow well 28 x 16 x 3 mm at (15, -5).” on a rectangular plate required one Qwen call. It selected a pocket with the original dimensions and position. The call took **320.590 ms**, including client initialization. This exceeds the step target before any UI action. All three scored instructions resolved locally, so the scored times do not predict latency on a model-assisted step.

To run the three ReflexLab tasks, follow the [Sculta and Codex setup](sculta.md#run-it-locally), then choose a new folder inside the configured MCP root. Omit `--decision` for fully local planning. With that option the CLI reads `QWEN_API_KEY` from the environment only when a decision is needed.

~~~sh
python3 -m pip install -e '.[web,cloud]'
python3 -m scripts.sculta_bench --suite transfer --codex --show --decision --output outputs/sculta-workspace/retest-01
~~~

The public runner reuses a browser and transport across fresh page contexts. The measured run restarted both for each submission. The runner supports a separate `--manual` comparison and does not invoke Skydive. To verify the published summary without a browser, account or key, run `python3 -m unittest discover -s tests -p 'test_sculta_constraint_results.py'`.
