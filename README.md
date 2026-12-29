# ReflexLab

[**Download for Mac (DMG)**](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-macOS-arm64.dmg) · [**Interactive 3D demo (HTML)**](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-Explorer.html) · [Release notes](https://github.com/shiy08166-lab/ReflexLab/releases/tag/v0.3.0-alpha.1) · [Checksums](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/SHA256SUMS.txt)

**v0.3.0-alpha.1 pre-release** · Apple Silicon · macOS 14 or later · English and Simplified Chinese

ReflexLab measures how long it takes a computer agent to complete each step of a task. **Try the offline test or the 3D demo without an API key.** The Mac app runs without a separate Freefall installation.

<p align="center">
  <a href="https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-Explorer.html">
    <img src="docs/images/sculta-sensor.png" width="23%" alt="Sensor plate with a recessed face and mounting holes">
    <img src="docs/images/sculta-rail.png" width="23%" alt="Diagonal rail with three raised pads">
    <img src="docs/images/sculta-carousel.png" width="23%" alt="Carousel with five pockets and an offset hub">
  </a>
</p>

Click any part to download the **3D demo**. Open the HTML file in a desktop browser to rotate all three models and compare ReflexLab and Skydive step by step. No installation is required.

## Desktop previews

[Try the portable Windows x64 build](docs/windows.md) for local practice, read-only shopping in Chrome and Codex MCP. The Windows panel supports English, Simplified Chinese, Traditional Chinese, Japanese and Spanish. Each language includes editable examples for Apple US and Sanmin. The CI ZIP includes an offline checklist. [Connect Codex](docs/windows.md#ask-codex-to-run-a-task) from the panel, check the five MCP tools and ask your agent to run either example with Chrome connected. The panel can stay closed in local mode.

The [Mac source preview](docs/desktop.md#try-a-task) has the same five languages. Choose one in Trial setup or in **Settings → Language**. The published Mac Alpha 1 above still has its original two-language interface.

## Install the Mac app

1. Open the DMG and drag **ReflexLab Trial** to **Applications**. Eject the disk image, then launch the app from Applications.
2. Choose **Try it → Run offline test**. The simulation should show **4/4 tasks · 12/12 choices verified**. No browser, Python setup or desktop permissions are needed.
3. For a real search, [connect Chrome](docs/desktop-trial.md#try-a-read-only-search), open the task panel and enter **Search Apple for iPhone**.

This pre-release is signed locally without Apple Developer ID or notarization. If macOS blocks it, leave security settings in place and try the [standalone 3D demo](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-Explorer.html).

## How the two models work together

**Choose your planner and decision model independently.** The [Alpha 2 source preview](docs/desktop-trial.md#choose-your-models-in-alpha-2) lets you replace either model or both, even across providers. We recommend **DeepSeek Flash** for planning and **Qwen `decision-model`** for decisions. Both providers are optional.

Browser searches, prepared file drags and Codex MCP tasks use **local decisions by default**. In **On demand** mode, the planner turns the goal into a sequence of instructions in the background. ReflexLab can execute and verify explicit steps without waiting for the plan. When a step needs a default, the decision model receives that step’s instruction and the available choices.

![On-demand flow. The local engine runs explicit steps directly. For an inferred choice, the decision model receives the planner’s instruction and local candidates. ReflexLab checks the choice before acting and verifies the result.](docs/images/model-coordination.svg)

Each example below uses one planning call in **On demand** mode. Only the last few words change.

| Apple US request | Expected decision model calls |
| --- | --- |
| Search Apple for iPhone, filter Accessories and **open the first result** | **0** · The filter and result number are explicit. |
| Search Apple for iPhone, filter Accessories and **open details** | **1** · The model checks whether to open the first result by default. |

For an inferred filter or result number, ReflexLab proceeds only if the model selects the proposed option with **at least 0.80 confidence**. A missing or ambiguous target stops the task. After opening a product, ReflexLab checks its URL and heading before recording success.

## Optional API keys

- **Alpha 1 · Download above.** The sample uses the recommended pair. Open **Trial setup → Models** and enter your own DeepSeek key. For Qwen, choose **Token Plan** and enter your plan key, or choose **Beijing workspace** and enter your Model Studio workspace ID and its key. Check the consent box and choose **Run once with my keys**.
- **Alpha 2 · Source preview.** In **Trial setup → Models**, [configure each role](docs/desktop-trial.md#choose-your-models-in-alpha-2). Both accept compatible Chat Completions endpoints. The decision model also supports System One. Choose **Practice**, **Next desktop task** or **Next MCP task**. For a [live task](docs/desktop-trial.md#authorize-one-live-task), authorize one search or prepared Finder drag and start it within five minutes.

Each authorized task can make **one planning request and up to three decision requests**. In **Every step** mode, ReflexLab waits for the plan and asks the decision model to confirm each action. Live tasks can share search terms, public labels or sample filenames with your providers. Providers may charge for requests. The [benchmark CLI](docs/setup.md#cloud-mode) uses separate settings.

[Desktop guide](docs/desktop-trial.md) · [CLI quick start](#first-run) · [Build from source](docs/desktop.md) · [Benchmark results](#benchmark-results) · [Browser comparisons](#browser-comparisons) · [Benchmark protocol](docs/benchmark.md)

## Benchmark results

> [!IMPORTANT]
> **Native click benchmark · DeepSeek V4.1 Flash 1214 + Qwen `decision-model` + [Freefall](https://github.com/walidboulanouar/freefall)**
>
> DeepSeek planned the steps, Qwen selected a control and Freefall executed the clicks. ReflexLab connected the three, checked the result of each click and recorded the timings.

| Metric | Screenshot | AX text |
| --- | ---: | ---: |
| Tasks passed | 20/20 | 20/20 |
| Steps verified | 60/60 | 60/60 |
| Mean step | 394.75 ms | **158.08 ms** |
| P95 step | 744.00 ms | **175.66 ms** |
| Steps ≤ 178 ms | 0/60 | **57/60** |

**AX text** means labels read from the macOS accessibility tree. The two [historical runs](docs/benchmark.md#historical-experiments) used different UI toolkits and reused the same saved plans. Step times exclude initial planning and include any live fallback. The logs record `deepseek-flash`, which [DeepSeek updated on December 14](https://api-docs.deepseek.com/updates/).

The results below identify their own execution paths. The 3D retest ran locally. **178 ms is a project target.** We have no cost study or OSWorld score.

### On-demand decisions in the Mac app

**Both clients finished both tasks on the first attempt.** DeepSeek planned each task in the background. The instructions specified every choice, so the app made zero Qwen calls across 12 steps. Planning still used the API.

| Workflow | Every step · prior mean / P95 | On demand · mean / P95 | Steps under 178 ms |
| --- | ---: | ---: | ---: |
| Finder to TextEdit | 540.92 / 1,133.86 ms | **88.87 / 141.18 ms** | 6/6 |
| Apple US search, filter and open | 992.04 / 1,453.07 ms | 1,000.40 / 1,636.40 ms | 0/6 |

Each row combines one SwiftUI task and one Codex MCP task. P95 is the slowest of six steps. [See the full task times, background planning, earlier timeouts and test limits](docs/benchmark.md#on-demand-decisions-in-alpha-2).

### Local decisions on three ten-feature designs

**Both clients completed 3/3 on their first submissions.** ReflexLab met the 178 ms mean and P95 step targets on each design. On the sensor plate, local shape matching replaced one Qwen call. The first step fell from 316.09 to 60.19 ms. The other two parts took slightly longer than before.

[Download the interactive report](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-Explorer.html) · [View the HTML source](docs/sculta-explorer.html)

[![3D benchmark preview showing the sensor plate, both clients’ results and all ten step times. Both clients passed 3/3. ReflexLab used DOM controls and Skydive used the desktop.](docs/images/sculta-explorer.png)](https://github.com/shiy08166-lab/ReflexLab/releases/download/v0.3.0-alpha.1/ReflexLab-0.3.0-alpha.1-Explorer.html)

<details>
<summary>Compare task times for the three parts</summary>

| Sensor plate | Diagonal rail | Offset carousel |
| :---: | :---: | :---: |
| ReflexLab **587 ms** | ReflexLab **551 ms** | ReflexLab **562 ms** |
| Skydive 40,865 ms | Skydive 30,896 ms | Skydive 34,875 ms |

</details>

| Client | Mean step | P95 step | Steps ≤ 178 ms | Mean task | Qwen use |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | **53.13 ms** | **67.03 ms** | **32/32** | **0.567 s** | 0/3 |
| Skydive | 3,332.37 ms | 7,301.61 ms | 0/32 | 35.545 s | Unobserved |

Every submission started with a fresh browser. The ReflexLab decision cache started empty and recorded zero hits. A separate model request stopped without a usable answer, so this run provides no estimate of live cache savings.

These are three known prompts on one Sculta workbench. ReflexLab drives visible controls through the DOM. Skydive uses its desktop interface. Both may self-correct before export. Times span submission through export, with setup and prompt entry separate.

[Per-design results and fairness checks](docs/sculta-local-decisions.md) · [Six timing records](docs/data/sculta-local-decisions.csv) · [Run the suite](docs/sculta-local-decisions.md#reproduce-the-run) · [Try your own design](docs/sculta-constraints.md#try-your-own-design)

<details>
<summary>Earlier Sculta runs and the original scoring audit</summary>

### First run with the frozen planner

The earlier client asked Qwen on 1/3 tasks. Both clients completed 3/3. The sensor plate exceeded the per-design P95 target.

| Client | First submissions | Mean step | P95 step | Steps ≤ 178 ms | Mean task |
| --- | ---: | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | **65.44 ms** | **150.37 ms** | **31/32** | **0.698 s** |
| Skydive | 3/3 | 3,113.78 ms | 5,998.55 ms | 0/32 | 33.214 s |

[Original prompts and timings](docs/sculta-composition.md) · [First six records](docs/data/sculta-composition.csv)

### 3D modeling with geometric constraints

**Both clients completed 3/3 on their first submissions.** ReflexLab now derives positions from distances, angles and references to earlier features. It solved the previously missed bolt pattern locally. All 23 full steps stayed under 178 ms, including planning, interaction and rendering.

| Two-pocket manifold | Two-height saddle | Bolt-circle flange |
| :---: | :---: | :---: |
| ![Two recesses with offset drains and two holes through the center rib](docs/images/sculta-manifold.png) | ![Unequal raised pads with a recessed center channel](docs/images/sculta-saddle.png) | ![Circular plate with a square recess, central bore and four perimeter holes](docs/images/sculta-flange.png) |
| ReflexLab **483 ms** | ReflexLab **416 ms** | ReflexLab **475 ms** |
| Skydive 16,950 ms | Skydive 22,630 ms | Skydive 28,143 ms |

| Client | First submissions | Mean step | P95 step | Mean task |
| --- | ---: | ---: | ---: | ---: |
| ReflexLab | 3/3 | **59.72 ms** | **83.98 ms** | **0.458 s** |
| Skydive | 3/3 | 2,944.47 ms | 4,923.51 ms | 22.574 s |

This retest used three known English prompts on the same Sculta workbench. ReflexLab used local planning and DOM controls. The optional Qwen model received **zero requests** in the scored run. Skydive used its desktop interface. Task timing covers submission through export. Setup and prompt entry are recorded separately.

[Try your own design](docs/sculta-constraints.md#try-your-own-design) · [Full comparison and limitations](docs/sculta-constraints.md) · [Six timing records](docs/data/sculta-constraints.csv)

### First attempt on these designs

Skydive finished 3/3 and the earlier ReflexLab planner finished 2/3 after the scoring audit. ReflexLab stopped before its first edit on the bolt-circle prompt.

On the **two designs both completed**, each client made 15 steps. ReflexLab averaged **58.25 ms** per step with a **75.22 ms** P95. Skydive averaged **2,681.99 ms** with a **4,991.23 ms** P95. Both produced identical files on those designs. The first scoring pass counted two nearly identical floor heights as separate surfaces and rejected both saddle exports. The audit used the original files and timestamps.

[First transfer run and audit](docs/sculta-transfer.md) · [Six timing records](docs/data/sculta-transfer.csv)

### Original three 3D modeling tasks

**Both clients finished 3/3.** Each pair produced byte-identical STL meshes and PNG previews. On these three prepared tasks, ReflexLab averaged **0.206 s** from prompt submission to export and Skydive averaged **9.352 s**.

| Spacer | Recessed tray | Offset mount |
| :---: | :---: | :---: |
| ![Circular spacer with a central bore](docs/images/sculta-spacer.png) | ![Rectangular pocket with an offset drain](docs/images/sculta-tray.png) | ![Raised pad with two through holes](docs/images/sculta-mount.png) |
| ReflexLab **186 ms** | ReflexLab **168 ms** | ReflexLab **263 ms** |
| Skydive 7,765 ms | Skydive 7,880 ms | Skydive 12,411 ms |

Both used the same local browser controls backed by Sculta MCP. ReflexLab used a task-specific English grammar and DOM controls. Skydive interpreted the prompts through its desktop interface. Setup and prompt entry were outside the timer. The ratio of mean times, **45.46×**, applies only to these three tasks on one Mac.

[Run the modeling benchmark](docs/sculta.md) · [Inspect the six timing records](docs/data/sculta-modeling.csv)

</details>

### Desktop drags and browser tasks

**SwiftUI finished 10/10 similar-name tasks after the takeover changes. Codex MCP finished 9/10.** Both clients kept mean and P95 step times below 178 ms. An input signal paused the last MCP task before any file crossed into TextEdit. [See the retest and the safety checks](docs/drag-takeover.md).

The first two sections use the same ten Skydive runs with similar filenames. Different rounds qualified for timing in each section. The three [distinct-name retests](docs/drag-first.md) share a separate [historical Skydive reference](docs/drag-stability.md). All drag tests start with prepared Finder and TextEdit windows.

![Completion, full steps and task times across nine drag and three browser experiments. The takeover section uses historical Skydive results for the same file orders. The text version follows.](docs/images/benchmark-results.svg)

All submissions count toward completion. The chart compares times within rounds where every participating client finished. If no round qualifies, each client's own finishes appear without a ranking. A dash means no completed sample.

<details>
<summary>Read the results as text and check the timing rules</summary>

<!-- benchmark-table:start -->

| Experiment | Metric | SwiftUI | Codex MCP | Skydive |
| --- | --- | ---: | ---: | ---: |
| Drag · Takeover checks | Tasks completed | 10 / 10 | 9 / 10 | 10 / 10 (historical) |
| Drag · Takeover checks | Mean full step | 133 ms | 136 ms | 2,780 ms (historical) |
| Drag · Takeover checks | P95 full step | 165 ms | 176 ms | 6,421 ms (historical) |
| Drag · Takeover checks | Mean task | 0.40 s | 0.41 s | 8.34 s (historical) |
| Drag · Takeover checks | Median task | 0.39 s | 0.41 s | 8.53 s (historical) |
| Drag · Similar names, Rapid | Tasks completed | 9 / 10 | 10 / 10 | 10 / 10 (later session) |
| Drag · Similar names, Rapid | Mean full step | 128 ms | 129 ms | 3,137 ms (later session) |
| Drag · Similar names, Rapid | P95 full step | 172 ms | 171 ms | 6,421 ms (later session) |
| Drag · Similar names, Rapid | Mean task | 0.38 s | 0.39 s | 9.41 s (later session) |
| Drag · Similar names, Rapid | Median task | 0.37 s | 0.39 s | 8.53 s (later session) |
| Drag · Rapid startup | Tasks completed | 10 / 10 | 10 / 10 | 10 / 10 (historical) |
| Drag · Rapid startup | Mean full step | 131 ms | 134 ms | 2,894 ms (historical) |
| Drag · Rapid startup | P95 full step | 172 ms | 165 ms | 6,909 ms (historical) |
| Drag · Rapid startup | Mean task | 0.39 s | 0.40 s | 8.68 s (historical) |
| Drag · Rapid startup | Median task | 0.40 s | 0.40 s | 7.39 s (historical) |
| Drag · Rapid | Tasks completed | 10 / 10 | 10 / 10 | 10 / 10 (historical) |
| Drag · Rapid | Mean full step | 134 ms | 132 ms | 2,894 ms (historical) |
| Drag · Rapid | P95 full step | 182 ms | 191 ms | 6,909 ms (historical) |
| Drag · Rapid | Mean task | 0.40 s | 0.40 s | 8.68 s (historical) |
| Drag · Rapid | Median task | 0.40 s | 0.40 s | 7.39 s (historical) |
| Drag · Window checks | Tasks completed | 10 / 10 | 10 / 10 | 10 / 10 (historical) |
| Drag · Window checks | Mean full step | 1,471 ms | 1,476 ms | 2,894 ms (historical) |
| Drag · Window checks | P95 full step | 1,563 ms | 1,549 ms | 6,909 ms (historical) |
| Drag · Window checks | Mean task | 4.41 s | 4.43 s | 8.68 s (historical) |
| Drag · Window checks | Median task | 4.43 s | 4.43 s | 7.39 s (historical) |
| Drag · Earlier ten rounds | Tasks completed | 8 / 10 | 8 / 10 | 10 / 10 |
| Drag · Earlier ten rounds | Mean full step | 1,653 ms | 1,658 ms | 3,148 ms |
| Drag · Earlier ten rounds | P95 full step | 1,717 ms | 1,730 ms | 6,909 ms |
| Drag · Earlier ten rounds | Mean task | 4.96 s | 4.97 s | 9.45 s |
| Drag · Earlier ten rounds | Median task | 4.98 s | 4.98 s | 8.66 s |
| Drag · Similar filenames | Tasks completed | 3 / 3 | 3 / 3 | 3 / 3 |
| Drag · Similar filenames | Mean full step | 1,627 ms | 1,634 ms | 2,772 ms |
| Drag · Similar filenames | P95 full step | 1,712 ms | 1,692 ms | 6,187 ms |
| Drag · Similar filenames | Mean task | 4.88 s | 4.90 s | 8.32 s |
| Drag · Similar filenames | Median task | 4.90 s | 4.89 s | 8.03 s |
| Drag · Original three rounds | Tasks completed | 3 / 3 | 3 / 3 | 3 / 3 |
| Drag · Original three rounds | Mean full step | 1,619 ms | 1,654 ms | 6,095 ms |
| Drag · Original three rounds | P95 full step | 1,736 ms | 1,737 ms | 33,910 ms |
| Drag · Original three rounds | Mean task | 4.86 s | 4.96 s | 18.29 s |
| Drag · Original three rounds | Median task | 4.93 s | 4.96 s | 7.91 s |
| Drag · Strict placement | Tasks completed | 3 / 3 | 3 / 3 | 0 / 3 |
| Drag · Strict placement | Mean full step | 1,638 ms | 1,654 ms | — |
| Drag · Strict placement | P95 full step | 1,741 ms | 1,693 ms | — |
| Drag · Strict placement | Mean task | 4.91 s | 4.96 s | — |
| Drag · Strict placement | Median task | 4.97 s | 4.97 s | — |
| Cold browser · Native pointer | Tasks completed | 6 / 6 | 6 / 6 | 6 / 6 |
| Cold browser · Native pointer | Mean full step | 1,470 ms | 1,405 ms | 4,880 ms |
| Cold browser · Native pointer | P95 full step | 3,142 ms | 2,278 ms | 16,665 ms |
| Cold browser · Native pointer | Mean task | 9.60 s | 9.34 s | 20.39 s |
| Cold browser · Native pointer | Median task | 7.55 s | 7.70 s | 19.50 s |
| Cold browser · Adaptive waits | Tasks completed | 6 / 6 | 6 / 6 | 6 / 6 |
| Cold browser · Adaptive waits | Mean full step | 1,281 ms | 1,261 ms | 5,426 ms |
| Cold browser · Adaptive waits | P95 full step | 6,135 ms | 5,766 ms | 22,891 ms |
| Cold browser · Adaptive waits | Mean task | 8.71 s | 7.55 s | 20.17 s |
| Cold browser · Adaptive waits | Median task | 8.47 s | 7.52 s | 17.16 s |
| Cold browser · Standard input | Tasks completed | 5 / 6 | 6 / 6 | 5 / 6 |
| Cold browser · Standard input | Mean full step | 873 ms | 878 ms | 6,464 ms |
| Cold browser · Standard input | P95 full step | 1,677 ms | 2,246 ms | 25,117 ms |
| Cold browser · Standard input | Mean task | 5.76 s | 6.86 s | 23.72 s |
| Cold browser · Standard input | Median task | 5.67 s | 4.13 s | 25.01 s |

<!-- benchmark-table:end -->

A full step ends at observable evidence, including the wait for a page change or an inserted path. Cold browser task totals also include launching the browser and loading the first page. Drag tasks start with prepared windows. Codex MCP timing starts at tool invocation and excludes model deliberation. We use nearest-rank P95. For 30 steps the rank is 29. For 18 or fewer it is the maximum.

The browser rows come from three earlier experiments. Compare clients within a row. The site conditions and matched groups can differ across runs.

[Takeover checks](docs/drag-takeover.md) · [Similar names on Rapid](docs/drag-similar.md) · [First drop](docs/drag-first.md) · [Rapid drags](docs/drag-speed.md) · [Window checks](docs/drag-focus.md) · [Ten rounds and similar filenames](docs/drag-stability.md) · [Ordered paths](docs/ordered-drag.md) · [Strict placement](docs/benchmark.md#drag-comparison-after-the-fix) · [Native pointer](docs/benchmark.md#native-pointer-comparison) · [Adaptive waits](docs/benchmark.md#adaptive-catalog-waits) · [Standard input](docs/benchmark.md#cold-browser-comparison)

Run `python3 -m scripts.benchmark_table` from the repository root to rebuild both versions of the table from the [source CSVs](docs/data).

</details>

## ReflexLab Desktop 0.3.0 Alpha

**[Try the Mac app](docs/desktop-trial.md)** on Apple Silicon with macOS 14 or later. The trial build includes a local runtime, an unpacked Chrome extension and a setup panel in English and Simplified Chinese. Choose **Run offline test** for four practice tasks without a model account. The optional cloud sample uses your own keys for one run.

<details>
<summary>Preview the trial and its optional model controls</summary>

<img src="docs/images/desktop-trial.png" width="46%" alt="Trial home after four tasks and twelve simulated choices passed"> <img src="docs/images/desktop-trial-models.png" width="46%" alt="Optional model sample with empty key fields and an unchecked usage confirmation">

</details>

Press **Control + Option + R** on a Mac and try `On Arduino, search for "uno", filter by "Board" and open "Arduino Uno Rev3"`. The SwiftUI panel and Codex MCP accept the same supported instructions in all five languages. Watch each verified step, pause, resume or stop from either client.

- **Named results** on Arduino, Adafruit and Project Gutenberg use the optional catalog runtime. It reads DOM labels first, checks Chromium accessibility names next and falls back to local Vision OCR in a dedicated browser.
- **Native pointer** is optional on a single-display Mac. Choose a movement speed in the panel to watch clicks on named results. Move the mouse or type to take over. A detected verification prompt pauses the task for you. The [local gesture API](docs/desktop.md#use-the-gesture-api) also supports dragging.
- **Finder → TextEdit** uses the native pointer to drag sample files one at a time. [Prepare a local workspace](docs/desktop.md#drag-files-from-finder-into-textedit) and try `Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit.` SwiftUI and Codex MCP verify each inserted path.
- **Numbered results** on Apple US and Sanmin use the Chrome extension. Try “在三民书局搜索 Python，筛选繁体书，打开第二本”.

The local parser recognizes a limited set of search, filter, open and drag instructions. The default desktop workflow needs no model key, model download or macOS screen recording permission. The optional [Alpha 2 model pair](docs/desktop-trial.md#authorize-one-live-task) uses the same supported actions and verifies the outcome of each one.

[Build the local Mac app, set up Chrome and connect Codex](docs/desktop.md). The benchmark CLI below runs independently.

## Finder to TextEdit

### Takeover checks on similar filenames

SwiftUI completed the same file order it paused on in the earlier test. Across all ten rounds, each of its 30 drops took at most 178 ms. MCP completed 27 drops, with one above 178 ms. The pause in its final task counts against completion. We kept the original attempt and did not retry it.

| Client | Completed | Mean full step | P95 full step | Mean task | Median task |
| --- | ---: | ---: | ---: | ---: | ---: |
| SwiftUI | 10/10 | 132.934 ms | 165.330 ms | 398.802 ms | 398.072 ms |
| Codex MCP | 9/10 | 136.181 ms | 175.924 ms | 408.543 ms | 406.678 ms |
| Skydive · historical | 10/10 | 3,143.397 ms | 6,732.179 ms | 9,430.190 ms | 8,619.682 ms |

This table uses every finish for each client. The chart above uses the nine rounds all three completed. Timing starts at submission, after setup. ReflexLab parses a fixed instruction locally. The MCP clock excludes any model turn. This experiment measures a specific three-file workflow on one Mac.

[What changed and how to verify it](docs/drag-takeover.md) · [20 new submissions](docs/data/desktop-drag-takeover.csv) · [Historical runs](docs/data/desktop-drag-similar.csv)

### Similar filenames on Rapid

Each task required three paths in order, with filenames differing by digits, punctuation or version numbers. SwiftUI and MCP alternated for ten rounds on the #99 build. Skydive then ran the same instructions in the same order. Here are the results across **all finishes per client**. The chart above uses the nine rounds all three completed.

| Client | Completed | Mean full step | P95 full step | Mean task |
| --- | ---: | ---: | ---: | ---: |
| SwiftUI | 9/10 | 128.255 ms | 171.761 ms | 384.764 ms |
| Codex MCP | 10/10 | 127.697 ms | 170.615 ms | 383.091 ms |
| Skydive · later session | 10/10 | 3,143.397 ms | 6,732.179 ms | 9,430.190 ms |

Skydive took **24.62 times as long** as MCP on average across these ten prepared tasks on one Mac. ReflexLab used a fixed local parser. MCP timing starts at the tool call and excludes model deliberation. Including [fixture preparation and input staging](docs/drag-similar.md#time-outside-the-scored-interval) changes the ratio to **2.32×**. Neither ratio predicts performance on other computer tasks.

[Timing, completion and the pause](docs/drag-similar.md) · [All 30 submissions](docs/data/desktop-drag-similar.csv)

### Rapid startup

With the same ten file orders as the preceding run, SwiftUI averaged **131 ms** per full step (P95 **172 ms**) and Codex MCP averaged **134 ms** (P95 **165 ms**). Mean first-step latency fell by about 17 ms for each client. SwiftUI's mean task time fell from 402 to 393 ms. MCP's rose from 396 to 402 ms.

The first drop in SwiftUI round 8 took **179.257 ms**. The other 59 steps met the target. P95 uses the 29th of 30 sorted steps for each client. Setup, instruction staging and model deliberation are outside the timer. The Skydive column for this task uses the earlier ten standard filename runs.

[Compare all ten rounds](docs/drag-first.md) · [Rapid startup CSV](docs/data/desktop-drag-first.csv)

### Earlier Rapid drags

**Both clients finished 10/10 tasks. Mean full steps fell below 178 ms, but P95 still exceeded it.** On prepared Finder and TextEdit windows, SwiftUI averaged 134 ms per file with a P95 of 182 ms. Codex MCP averaged 132 ms with a P95 of 191 ms. All four steps over the target were first drops. Each three-file task took about 0.40 s on average, down from about 4.42 s in the previous session.

Rapid is an opt-in setting for sample drags. The comparison uses the same ten file orders across separate sessions. We reused the historical Skydive timings. These results apply to this task on one Mac.

[See the per-round comparison and timing rules](docs/drag-speed.md) · [Rapid CSV](docs/data/desktop-drag-speed.csv)

### Window checks

**SwiftUI and Codex MCP both completed 10/10 tasks** after the window checks changed. Mean task time was **4.41 s** for SwiftUI and **4.43 s** for MCP. The earlier Skydive run finished **10/10** and averaged **8.68 s** on the same file orders. We did not rerun Skydive. All 60 full steps in that session exceeded 178 ms at normal pointer speed.

[See per-round timings and the historical comparison](docs/drag-focus.md) · [Window checks CSV](docs/data/desktop-drag-focus.csv)

### Earlier three-client baseline

**Skydive completed 10/10 tasks. SwiftUI and Codex MCP each completed 8/10.** Three of the four ReflexLab stops involved a covered or inactive window. In the seven rounds all three clients finished, tasks averaged **4.96 s** for SwiftUI, **4.97 s** for MCP and **9.45 s** for Skydive.

In three separate rounds with similar filenames, each client finished **3/3**. These tasks used fresh samples, prearranged windows and a 75-second deadline. The client could correct mistakes during the original submission.

[See all 39 attempts, median times and failure details](docs/drag-stability.md) · [Standard CSV](docs/data/desktop-drag-stability.csv) · [Similar filenames CSV](docs/data/desktop-drag-challenge.csv)

### Earlier comparisons

In the earlier three-round test, all three clients completed **3/3** tasks when the observer accepted the three full paths in order and allowed corrections within the original submission. SwiftUI finished first in all three groups. Mean task times were **4.86 s** for SwiftUI, **4.96 s** for Codex MCP and **18.29 s** for Skydive.

One Skydive attempt took **39.12 s** including a correction. Its other two took **7.91 s** and **7.82 s**. Median task times were **4.93 s**, **4.96 s** and **7.91 s** for SwiftUI, MCP and Skydive, respectively. These results cover prepared windows and a small set of disposable files.

[All nine timings and scoring rules](docs/ordered-drag.md) · [Ordered-path CSV](docs/data/desktop-drag-ordered.csv)

<details>
<summary>Earlier drag tests with strict placement</summary>

In the previous strict comparison, **SwiftUI and Codex MCP each completed 3/3**. Each task required three separate drops at the end of a TextEdit document. Mean task time was **4.91 s** for SwiftUI and **4.96 s** for MCP. Skydive selected the correct first file each time but inserted its path before the header’s newline. The observer stopped on that edit in **3/3** attempts. There was no completed Skydive task to time.

[All nine attempts and timing rules](docs/benchmark.md#drag-comparison-after-the-fix) · [Anonymous CSV](docs/data/desktop-drag-rematch.csv)

### Original nine attempts and separate validation

Each client had to drag three sample files into TextEdit, one at a time. **Skydive finished 1 of 3 tasks** in the first comparison. Both ReflexLab clients stopped mid-drag on all three attempts. No file order produced a complete set of timings for a speed comparison.

![Correctly appended paths in nine first attempts and six separate follow-up trials. Only Skydive finished one original task. Both ReflexLab clients completed all three tasks in the follow-up.](docs/images/desktop-drag.svg)

A separate diagnostic showed that macOS can report the Finder window itself at its edge. After correcting that check, SwiftUI and Codex MCP each finished **3/3** in a ReflexLab-only follow-up. Mean task times were **4.90 s** and **4.98 s**. Skydive was absent from that six-run check.

[Read the protocol, failure analysis and timings](docs/benchmark.md#finder-to-textedit) · [First-attempt CSV](docs/data/desktop-drag.csv)

</details>

## Browser comparisons

### Cold starts with the native pointer

All three clients completed **6/6** tasks on Arduino, Adafruit and Project Gutenberg. Both ReflexLab entry points finished ahead of Skydive in each matched group. Cold tasks averaged **9.60 s** for SwiftUI, **9.34 s** for Codex MCP and **20.39 s** for Skydive.

![Mean step time including the page wait. SwiftUI took 1,470 ms, Codex MCP 1,405 ms and Skydive 4,880 ms.](docs/images/catalog-pointer.svg)

ReflexLab moved the Mac pointer and clicked 36 controls at normal speed. Its mean full steps were slower than in the previous browser experiment. **All 54 steps exceeded 178 ms.** This small comparison covers three read-only instructions with a local parser and direct MCP calls. Skydive's first run includes a client prompt. No website challenge appeared.

[Per-task results and timing rules](docs/benchmark.md#native-pointer-comparison) · [Try the native pointer](docs/desktop.md#native-pointer-on-macos) · [Recalculate from CSV](docs/data/catalog-pointer.csv)

<details>
<summary>Earlier comparisons with adaptive waits, standard browser input and open pages</summary>

### Cold starts with adaptive waits

All three clients completed **6/6** tasks across Arduino, Adafruit and Project Gutenberg. The two ReflexLab entry points finished ahead of Skydive in every group. **None of the 54 steps met the 178 ms target** once we included the wait for visible page evidence.

![Mean step including the page wait. SwiftUI took 1,281 ms, Codex MCP 1,261 ms and Skydive 5,426 ms. All three verified six of six tasks.](docs/images/catalog-readiness.svg)

The experimental worker watched DOM changes, checked controls during parsing and requested eligible detail pages while filtering. Page waits still consumed over 92% of ReflexLab's post-submission time. On the four groups shared with the earlier run, both ReflexLab clients had a **higher** mean step time. The experiment remains opt-in.

[Results, timing rules and the earlier baseline](docs/benchmark.md#adaptive-catalog-waits) · [Run the experiment](docs/catalog.md#adaptive-waits) · [Timing data](docs/data/catalog-readiness.csv)

### Starting with Chrome closed

We ran the same three catalog requests from a fresh browser process each time. A common launcher opened the starting page before submitting the original Chinese instruction to each client. The clock covered launch, page loads and all three actions.

![Cold starts on three public catalogs. SwiftUI verified five of six tasks and averaged 5.76 seconds for matched runs. Codex MCP verified six of six and averaged 6.86 seconds. Skydive verified five of six and averaged 23.72 seconds.](docs/images/cold-catalog.svg)

MCP completed **6/6** attempts. SwiftUI had one landing failure and Skydive had one client pause. Page waits took **87%** of SwiftUI time and **89%** of MCP time in the four groups where all three succeeded.

In a separate check each client completed **3/3** tasks. SwiftUI averaged **6.27 s**, MCP **6.97 s** and Skydive **15.48 s**. These numbers cover a constrained parser, a direct MCP tool call and three read-only tasks on one Mac.

[See the timing breakdown and failures](docs/benchmark.md#cold-browser-comparison) · [Recalculate the tables offline](docs/benchmark.md#recalculate-the-cold-browser-results)

### Identical natural-language instructions

We sent the same Chinese requests to SwiftUI, the registered Codex MCP tool and Skydive on Arduino, Adafruit and Project Gutenberg. SwiftUI verified **6/6** tasks, MCP **5/6** and Skydive **4/6**. In the three groups where all clients succeeded, SwiftUI finished first each time. Task times averaged **2.24 s**, **2.87 s** and **13.63 s**, respectively.

![Identical catalog instructions. Mean time from submission to the verified detail page was 2.24 s for SwiftUI, 2.87 s for MCP and 13.63 s for Skydive.](docs/images/natural-catalogs.svg)

Two Skydive attempts timed out, one during a pause and one with uncertain delivery. The observer missed an intermediate link on one MCP attempt. All three clients verified **3/3** in a separate check with a shorter sampling interval.

These tasks started with the catalog open. ReflexLab parsed a limited instruction format locally. The MCP timer started at tool invocation and excluded any Codex reasoning. This small test covers three read-only tasks on one Mac.

[See the exact instructions, every attempt and the scoring rules](docs/benchmark.md#desktop-and-mcp-with-identical-instructions) · [Try the app](docs/desktop.md)

### Structured CLI input on three public sites

On the retest, both tools verified **6 of 6 tasks**. ReflexLab finished faster in all six pairs, averaging **2.66 s** per task against Skydive's **9.97 s**. The optional ReflexLab CLI received structured labels. Skydive received a natural-language request. These numbers cover three tasks on one Mac.

![Retest results for Adafruit, Project Gutenberg and Arduino. Both tools passed six of six. ReflexLab averaged 2.66 seconds and Skydive averaged 9.97 seconds.](docs/images/catalog-retest.svg)

[The original test](docs/benchmark.md#original-paired-observations) verified **4 of 6** for each tool. Arduino appended a wildcard to the search query. We revised the query check for both tools and repeated all three sites. The locator uses DOM labels, Chromium accessibility names and optional local OCR. The Desktop extension continues to handle the original two stores.

[Try the generic locator](docs/catalog.md) · [See the protocol, failures and retest](docs/benchmark.md#generic-catalog-comparison)

### Desktop alpha with store-specific adapters

Both tools verified four of four tasks. The Desktop alpha averaged **8.94 s** and Skydive **11.56 s** on Apple US and Sanmin. This earlier test started with a prepared search link and used dedicated adapters. Its timings are separate from the new-site comparison.

![Per-site means for Apple US and Sanmin with two verified runs per tool and site](docs/images/desktop-shopping.svg)

[See the four original pairs and limitations](docs/benchmark.md#desktop-shopping-comparison).

</details>

## First run

Use Python 3.11 or newer. The default benchmark runs in memory with zero runtime dependencies. It needs no keys, network, browser or desktop permissions.

~~~sh
git clone https://github.com/shiy08166-lab/ReflexLab.git
cd ReflexLab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
reflexlab bench --out reports/first.json
~~~

On Windows, create the environment with `py -3.11 -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1` in PowerShell. You can also run `python -m reflexlab bench` directly from the project root.

Expect 4 tasks and 12 verified stages. The smoke test feeds each target label to a lexical matcher. It checks shuffling, selection, verification and reporting. It measures neither AI accuracy nor desktop latency. Try `reflexlab bench --lexical` to see how the same matcher handles paraphrases, including misses.

## Blue-square reaction test

On one Mac, ReflexLab and Skydive took turns clicking a blue square as it
moved around a 16 × 16 grid. Each ran three 60-second rounds in the same
window. Neither system missed a click.

| System | Mean latency | P95 | Click accuracy | Clicks/min |
| --- | ---: | ---: | ---: | ---: |
| ReflexLab (local color classifier) | 30.01 ms | 33.61 ms | 5,985/5,985 (100%) | 1,995 |
| Skydive (desktop app) | 727.02 ms | 880.64 ms | 246/246 (100%) | 82 |

**The 24.2× ratio applies only to mean reaction time on this blue-square test**
(Skydive divided by ReflexLab). ReflexLab used a model trained to recognize
the target color. This result does not measure general cross-application
performance.

[See all six rounds, timing rules and the same-target comparison](docs/benchmark.md#blue-square-reaction-test).

## Live GitHub stability results

The agent opened **10 of 10 pull requests** and verified all four required
CI jobs on the first attempt in each trial. The full workflow averaged
**47.73 s** (P95 **62.04 s**), including **37.16 s** of CI waiting on average.

Across 40 steps, local rule decisions averaged 0.006 ms (P95 0.013 ms).
Action responses averaged 1,160.33 ms (P95 3,226.25 ms), above the 178 ms
target. The five slowest responses were all remote publication steps.
This fixed workflow used no model calls. One polling connection error
recovered without restarting the workflow.

[See all ten trials, timing boundaries and limitations](docs/benchmark.md#live-github-stability-results).

## Choose a benchmark

| Mode | What runs | Requirements |
| --- | --- | --- |
| `bench` | Four synthetic workflows with in-memory receipts | Python |
| `bench --cloud` | Flash plans, Qwen chooses a candidate ID, Flash can retry once | Two paid API accounts |
| `bench native --live` | Real clicks on a six-button AppKit fixture with AX verification | macOS, Freefall, Accessibility |
| `bench native --live --cloud` | The complete Flash + Decision + Freefall path | Both sets of requirements |
| `python -m reflexlab.catalog` | Generic search, facet and named detail checks | Playwright and Chromium, optional macOS Vision |
| `bench web --site books` | English sandbox catalog navigation | Playwright and Chromium |
| `bench web --site apple-us` | Search, filter and verify a product title | Playwright and Chromium |
| `bench web --site sanmin --warm` | Stream HTML, preload details and verify live links | Chromium, optional cloud routing |

See [installation and configuration](docs/setup.md), [benchmark protocol and results](docs/benchmark.md) and [historical experiments in Chinese](docs/history.zh-CN.md).

## Live English example

~~~sh
python -m pip install '.[web]'
python -m playwright install chromium
reflexlab bench web --site books
reflexlab bench web --site apple-us
~~~

Use `--browser chrome` with an existing Chrome installation instead of downloading Chromium. The browser starts in a fresh context. These commands contact third-party websites. They do not sign in or place orders.

## How it works

1. Split the goal into steps or use fixture instructions. Shuffle controls independently for each task and repeat.
2. Expose candidate IDs and labels. Validate the decision and confidence before acting. In native mode read the accessibility tree again before clicking.
3. Check the event receipt against the expected button. A wrong or uncertain cloud decision can trigger a single planner fallback. Save misses and actual attempts.
4. On the bookstore route, run search and filtered-page preparation concurrently. Decode incoming HTML incrementally, prepare the first product and check its link and title against the visible page before switching tabs.

**Where Freefall fits.** Our [native CLI benchmark](reflexlab/native.py) uses [Freefall](https://github.com/walidboulanouar/freefall) for its executor, session clock and macOS Quartz backend. Install it for [`bench native --live`](docs/setup.md#real-macos-clicks). ReflexLab Desktop uses its own [Quartz pointer driver](reflexlab/mac_pointer.py), a Chrome extension and Playwright. The DMG does not bundle or require Freefall. The historical screenshot, Glance and MLX experiments are documented separately.

## Development

~~~sh
python -m unittest discover -s tests -v
python scripts/benchmark.py
reflexlab bench --out reports/second.json
reflexlab compare reports/first.json reports/second.json
~~~

Contribute via pull request. Keep credentials, browser data, private paths and raw run reports out of commits. Include the exact mode and sample count with any performance claim.

[MIT](LICENSE) · ReflexLab contributors. Third-party packages retain their own licenses.

## Continuous integration

Pull requests targeting main and pushes to main run the unit suite on Python
3.11 and 3.13, Ruff linting, compilation and an offline regression check.
The fixed seed must complete 20 tasks and 60 first-click successes without
model requests. Mean and nearest-rank P95 must each stay within 178 ms.
These are in-memory fixture timings. They do not measure browser or GitHub
latency. Download the offline-benchmark artifact within 14 days.

~~~sh
python -m pip install ruff==0.11.12
ruff check .
python -m unittest discover -s tests -v
python -m reflexlab bench --seed 1729 --repeats 5 --out reports/ci.json
python scripts/check_benchmark.py reports/ci.json
~~~

### Required checks for main

Open a pull request from a branch that is up to date with main. Before
merging, check both Python test jobs, Code quality and Offline benchmark
regression. If a check fails, open its log in the Checks tab, reproduce the
failure locally and push the fix to the same branch. Confirm the checks
belong to the latest commit.
