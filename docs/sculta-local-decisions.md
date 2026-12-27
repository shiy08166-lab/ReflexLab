# Local decisions on the same three Sculta designs

**Both clients passed all three first submissions. ReflexLab met the 178 ms mean and P95 step targets on each design.** The sensor plate's first step fell from 316.089 to 60.185 ms when the planner resolved a shape locally. All three scored ReflexLab submissions began with an empty decision cache. None required a remote call or reused a cached answer.

This is a retest of the [three known prompts](sculta-composition.md#verbatim-prompts). The same planner had missed the per-design P95 target on the sensor plate in the [first run](sculta-composition.md). The change addresses overall shape interpretation. The planner receives the instruction and observed stock, with no access to task IDs, expected coordinates or grading data.

## Explore the measurements

Save [the standalone HTML explorer](sculta-explorer.html) and open it locally. It works offline without a server, API key or installation. The [preview](images/sculta-explorer.png) shows the retest with all designs selected.

- Switch between **First run** and **Retest**. **Download CSV** saves the six anonymous records for that run.
- Choose a design and switch **Results** to **Selected** to see that part alone. Drag the model or use the arrow keys. **Top** changes the viewpoint, **Mesh** reveals the triangles and **Home** resets the view when the canvas has focus.
- Select a step in the log-scale chart to inspect both times. **All step timings** lists the underlying intervals. **Include setup & typing** adds preparation to both task columns in the comparison table. The step measurements stay fixed.

The HTML embeds the two public CSVs, the original prompts and one indexed mesh per design. All four STL hashes for each design agree across clients and runs. To check that the embedded data matches the repository, run `python3 -m scripts.build_sculta_explorer --check` from the repository root. The builder reassembles each binary STL in memory and verifies its SHA-256. Run without `--check` to refresh the page after editing the CSVs. Use `--artifacts PATH` to read the paired `NN-design-client/part.stl` exports if rebuilding the geometry. The builder accepts only exports matching the published hashes.

## Per-design results

Each row is one first submission, in actual running order. All times are milliseconds. A design passes the joint target only if the export passes verification and **both** its mean and nearest-rank P95 step times are at most 178 ms. For 10 or 11 steps, P95 is the maximum.

| Design | Client | Steps | Mean step | P95 step | Complete task | Both latency limits |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Sensor plate | ReflexLab | 10 | 58.740 | 76.190 | 587.400 | Pass |
| Sensor plate | Skydive | 10 | 4,086.478 | 12,017.116 | 40,864.781 | Miss |
| Diagonal rail | Skydive | 11 | 2,808.768 | 3,870.322 | 30,896.451 | Miss |
| Diagonal rail | ReflexLab | 11 | 50.053 | 58.311 | 550.586 | Pass |
| Offset carousel | ReflexLab | 11 | 51.111 | 64.697 | 562.223 | Pass |
| Offset carousel | Skydive | 11 | 3,170.421 | 7,301.610 | 34,874.634 | Miss |

| Client | Verified | Mean step | P95 step | Steps ≤ 178 ms | Mean task | Median task | All three tasks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | 53.132 | 67.034 | 32/32 | 566.736 | 562.223 | 1,700.209 |
| Skydive | 3/3 | 3,332.371 | 7,301.610 | 0/32 | 35,545.289 | 34,874.634 | 106,635.866 |

Pooled P95 selects the 31st of 32 sorted steps. Every complete task took longer than 178 ms. Including browser setup, focus and prompt entry, mean times were 1,746.568 and 45,523.813 ms respectively. The ratio of mean submission-to-export times was 62.72× (Skydive divided by ReflexLab). It describes this particular setup on one Mac. There is only one observation per design per client.

## What changed from the first run

| Design | Previous ReflexLab task | Current ReflexLab task | Previous Skydive task | Current Skydive task |
| --- | ---: | ---: | ---: | ---: |
| Sensor plate | 1,008.240 | 587.400 | 30,944.750 | 40,864.781 |
| Diagonal rail | 545.803 | 550.586 | 25,742.788 | 30,896.451 |
| Offset carousel | 540.008 | 562.223 | 42,953.520 | 34,874.634 |

On the sensor plate, one local semantic match replaced the previous 234.355 ms Qwen request. The other two ReflexLab tasks took 4.783 and 22.215 ms longer. Skydive finished the carousel 8,078.886 ms sooner. Browser, service and machine variability can affect these differences. A single paired run cannot isolate the contribution of each optimization.

| ReflexLab design | Planning including stock read | Local prediction | Stock read | Overlap | Semantic hits | Cache hits | Qwen requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sensor plate | 4.676 | 3.275 | 2.711 | 2.667 | 1 | 0 | 0 |
| Diagonal rail | 1.346 | 0.124 | 1.006 | 0.124 | 0 | 0 | 0 |
| Offset carousel | 1.633 | 0.108 | 1.139 | 0.108 | 0 | 0 | 0 |

The model intervention rate counts every ReflexLab submission with at least one attempted decision request, including failures, divided by all submitted tasks. It fell from **1/3 (33.3%) to 0/3 (0%)**. The local button ranker runs separately. Skydive's internal model calls are unobservable. Durations overlap, so the planning columns cannot be added together. The previous planner clock started after the stock read. Step timing includes that read in both runs.

### The cache and a separate unsuccessful request

After the six scored submissions, a separate headless check asked Qwen to classify an unfamiliar term. It stopped after 10,073.929 ms in the decision path without a usable answer or a UI edit. There was no warm repeat. Its cause cannot be inferred from the timing. A deterministic offline chooser produced 24 first misses and 24 hits on exact repeats, with identical features. That control validates reuse only. **There is no measured live cache speedup or guarantee of a sub-178 ms remote decision.**

## How the planner works

- **Local semantics.** The exact grammar runs first. For an unfamiliar term, the [local matcher](../reflexlab/model_semantics.py) checks a noun class against explicit shape modifiers, the operation verb and the role of the dimensions. It can abstain. Conflicting cues or impossible geometry stop the plan. A single available operation alone is insufficient.
- **Decision reuse.** An opt-in chooser owns an in-memory LRU cache with at most 128 entries and a five-minute lifetime. The key is a digest of the model, normalized clause and ordered candidate descriptions. Only the feature class is saved, with a minimum confidence of 0.90 and only after the whole plan validates. A choice between 0.80 and 0.90 can be used once. Every request solves positions and checks the current stock before looking up the classification. Use a new chooser per session or clear its cache when changing configuration.
- **Overlap.** After timed handoff, one worker parses and classifies the instruction locally as the browser reads the visible stock. The result is tentative. An external request requires a valid placement and candidate set. No edit occurs until the entire plan validates.

The 81 word entries come from the noun graph of [WordNet 3.0](https://wordnetcode.princeton.edu/3.0/). The [generator](../scripts/build_shape_terms.py) reads the selected senses and direct hyponyms in the same lexical category. Its only inputs are the release's noun data and license. The [bundled index](../reflexlab/shape_terms.json) contains the [WordNet notice](https://wordnet.princeton.edu/license-and-commercial-use). To regenerate it from an extracted release, run `python3 -m scripts.build_shape_terms /path/to/WordNet-3.0`. Normal use requires no dictionary download. This bounded English matcher can miss valid paraphrases or misread a word with several senses.

## Fairness checks

- The [six anonymous records](data/sculta-local-decisions.csv) use the same English prompts, first-client order, 150-second timeout, starting stock, initial page pixels, program versions and [independent scoring](sculta-composition.md#outcome-checks) as the [previous records](data/sculta-composition.csv). All three pairs produced byte-identical STL, PNG and Sculta source files. All six meshes also matched their respective prior STL hashes and passed re-import.
- Both clients used the visible controls and Sculta MCP. The prompt allows only the workbench and excludes scripts, other tabs and other apps. ReflexLab itself is a purpose-built controller with direct DOM access to those controls. Skydive operates through its desktop interface. This gives the local controller a structural advantage. The test does not compare general agent capabilities or measure Skydive with every tool it could use.
- The same Skydive binary and submission driver were used again. No speed or model setting was changed. Focus waits and paced typing are outside the task timer. It starts at local planner handoff or immediately before Return in Skydive and ends at the workbench's completed export event. The 25 ms observer poll does not determine completion timestamps. Setup, post-export grading and cleanup are separate.
- Both clients could correct an edit before the first export. Skydive corrected one rejected carousel input without another prompt. The fourth step includes that time. Every submitted task was retained.
- For this run, notice inspection moved to a background worker and trace writes moved outside the timed interval. The foreground watchdog and checkpoint callback bodies accumulated about 77.62 ms across the three Skydive tasks. These measurements describe the observed callback bodies only. They cannot rule out scheduler, UI or service overhead. We subtracted **zero** time from either client. The first Skydive sensor step took 12,017.116 ms. There is no service-side trace to explain it.

## Reproduce the run

Use the [Sculta and Codex setup](sculta.md#run-it-locally). Start with an unused output directory under the registered MCP root. The measured code was frozen at `f1258f5`, based on `73cb0ce`. The task definitions, geometry solver and grader were unchanged.

~~~sh
python3 -m scripts.sculta_bench --suite composition --codex --show --output outputs/sculta-workspace/local-01
~~~

The command uses local planning. The measured run also enabled `--decision` with the cloud extra and an existing Qwen configuration. When enabled, a valid but unresolved clause can make a paid request. The public CLI uses `QWEN_API_KEY` only when required. It reuses one chooser and browser across fresh contexts, while the measured protocol created a new chooser, browser and transport for every submission. The CLI never operates a Skydive account. Inspect the per-task `planner` record for semantic matches, cache hits, model decisions and the overlap between prediction and stock inspection.

To verify the timing tables without a browser, model account or key, run `python3 -m unittest discover -s tests -p 'test_sculta_local_results.py'`.
