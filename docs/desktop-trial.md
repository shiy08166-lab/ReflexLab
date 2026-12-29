# Try ReflexLab Desktop on a Mac

**The public download is 0.3.0 Alpha 1.** It runs on Apple Silicon with macOS 14 or later. You can try the local exercise without Terminal, a separate Python installation, a browser, an account or an API key. The interface supports English and Simplified Chinese.

**No Freefall installation is needed.** [Freefall](https://github.com/walidboulanouar/freefall) executes clicks in the [native CLI benchmark](setup.md#real-macos-clicks). The trial app uses a Chrome extension, Playwright and its own macOS Quartz pointer driver. The Alpha 2 source preview adds [independent model selection](#choose-your-models-in-alpha-2) for practice and [live desktop and MCP tasks](#authorize-one-live-task).

[Desktop source guide](desktop.md) · [Supported instructions](desktop.md#try-a-task) · [Offline 3D explorer](sculta-explorer.html)

## First run

1. Look for `ReflexLab-0.3.0-alpha.1-macOS-arm64.dmg` in the project's [Releases](https://github.com/shiy08166-lab/ReflexLab/releases). If the test build is unavailable, use the [source guide](desktop.md) or download the standalone HTML explorer.
2. Open the disk image, drag **ReflexLab Trial** to **Applications**, eject the image and open the copied app. Keep it there so Chrome and MCP can find it. Quit any other copy of ReflexLab first to avoid shortcut conflicts.
3. Select **Try it → Run offline test**. A successful run shows **4/4 tasks · 12/12 choices verified**. These choices take place in memory. The test never moves your pointer or changes desktop settings.
4. Choose **Open task panel** to try desktop controls. **Trial setup** takes you back to the first screen.

<img src="images/desktop-trial.png" width="420" alt="ReflexLab Trial after a successful offline test">

**This test build has an ad hoc signature. It has no Apple Developer ID signature or notarization.** macOS may block a downloaded copy. Leave your security settings in place. The [Apple signing overview](https://developer.apple.com/developer-id/) explains the distinction. The separately downloadable `ReflexLab-0.3.0-alpha.1-Explorer.html` lets you rotate the 3D parts and compare recorded timings offline. It has no desktop controls.

## Try a read-only search

Choose **Browser** in setup. A browser is a separate download. Use one browser mode at a time. To switch, finish the task and quit the previous browser first.

| Option | Setup | Sites |
| --- | --- | --- |
| Chrome for Testing | Download the stable **mac-arm64** Chrome build from [Google](https://googlechromelabs.github.io/chrome-for-testing/). Unzip it, move the browser app to Applications and select it with **Choose browser app…**. ReflexLab starts an isolated profile and loads the bundled extension. | Apple US, Sanmin, Arduino, Adafruit, Project Gutenberg |
| Google Chrome | Select **Register Chrome host**, then **Copy folder path**. Open `chrome://extensions` in Chrome, enable **Developer mode**, choose **Load unpacked**, press ⇧⌘G and paste the path. Leave Chrome open. | Apple US and Sanmin |

Start with **Search Apple for iPhone** and press **⌘ Return**. For a three-step task, try **Search Apple for iPhone, filter Accessories and open the first result**. Check the product heading in the browser. [More examples](desktop.md#try-a-task) include Chinese instructions.

**Early test results.** The packaged extension verified search, filter and open on local replicas of both stores. A live Apple US retry completed. Other live attempts stalled during page loading, including Sanmin. Start with offline practice if the network is unreliable.

The website receives your search. Regular Chrome may use an existing sign-in. The extension has access to Apple US and Sanmin and works in the tab it creates for the task. The other three catalogs use the bundled Playwright driver in a dedicated browser. Network delays, site changes and availability can stop verification. Check the visible tab before retrying. Leave any verification challenge to the user.

| Shortcut | Action |
| --- | --- |
| ⌃⌥R | Show or hide the panel. The menu bar icon also works. |
| ⌃⌥P | Pause or resume a desktop task. A navigation already in progress may finish. |
| ⌃⌥S | Stop the remaining actions and leave the tab open for inspection. |

Browser mode is the default. Native pointer control and [prepared Finder drags](desktop.md#drag-files-from-finder-into-textedit) are optional and require the [macOS input permissions](desktop.md#native-pointer-on-macos) described in the source guide. For trial builds, choose the trial app and its bundled runtime if prompted. You can leave these permissions off for ordinary browser tasks.

## Optional cloud sample

**Model assistance is optional.** Enter your own account details in **Trial setup → Models**. Practice uses a fixed example with six controls per step and checks each choice in memory. The Alpha 1 download limits provider access to this exercise. The [benchmark CLI](setup.md#cloud-mode) has its own settings.

### Use the recommended pair in Alpha 1

The [published Alpha 1 app](https://github.com/shiy08166-lab/ReflexLab/releases/tag/v0.3.0-alpha.1) uses a fixed pair for this sample.

<img src="images/desktop-trial-models.png" width="420" alt="Alpha 1 with empty DeepSeek and Qwen key fields and a consent box for a single run">

1. Open **Trial setup → Models** and enter your own [DeepSeek API key](https://api-docs.deepseek.com/). The planner uses `deepseek-flash`.
2. For Qwen `decision-model`, choose [Token Plan](https://help.aliyun.com/zh/model-studio/token-plan-decision-model) and enter only your plan key on the Qwen side. If you use a [Model Studio workspace in Beijing](https://help.aliyun.com/zh/model-studio/decision-model-api), choose **Beijing workspace** and enter the workspace ID and its key. A workspace ID identifies your cloud account's project. Enter the ID alone in that field.
3. Check the consent box and choose **Run once with my keys**.

### Choose your models in Alpha 2

This is a [source preview](#build-and-verify-a-candidate). The Alpha 1 download above keeps its original interface.

<img src="images/desktop-trial-pair.png" width="420" alt="Alpha 2 Models tab with Next desktop task and On demand selected, separate model controls and one-task consent">

1. Open **Trial setup → Models**. Select **Practice**, **Next desktop task** or **Next MCP task**. Keep **DeepSeek Flash** for planning or select **Custom chat**.
2. Select **Qwen**, **Custom chat** or **System One** for decisions. You can change either role by itself. **Use recommended pair** restores the presets and clears the keys.
3. For each custom role, enter a trusted API URL, the provider's model ID and the key for that endpoint. Enter the URL first. Changing a destination clears the key for that role.
4. Review the selected endpoints and request limit. Check the consent box. For practice, choose **Run once with my models**. A successful practice run shows **1/1 task · 3/3 choices verified**. For a real task, follow the steps below.

| Setting | Endpoint | Expected response |
| --- | --- | --- |
| Custom chat for planning | Chat Completions | Message content containing a JSON array with one short English instruction per requested step (one to three) |
| Custom chat for decisions | Chat Completions | Message content containing one candidate ID and confidence, e.g. `{"id":"C2","confidence":0.96}` |
| System One for decisions | System One | `answers.button.choice` and `answers.button.confidence` |

Use an HTTPS URL ending in `/chat/completions` or `/systemone`. A base ending in `/v1` expands to the selected route. Remote endpoints must accept Bearer authentication. Use the separate key field and leave credentials, query strings and fragments out of URLs. Both Chat Completions roles read `choices[0].message.content`. The decision must name a supplied ID and give a confidence from 0 to 1. When an action needs a decision, a service error, a disagreement with the requested target or confidence below 0.8 stops that action.

A local service can use a base such as `http://127.0.0.1:11434/v1` if it is already running and supports the selected format. Plain HTTP is restricted to keyless loopback (`localhost`, `127.0.0.1` or `[::1]`). The app includes no model weights or model server.

### Authorize one live task

Choose a mode in **Models** after selecting **Next desktop task** or **Next MCP task**.

| Mode | What happens on a live task |
| --- | --- |
| **Every step** (default for authorized tasks) | Wait for the plan, then ask the decision model to confirm each action. |
| **On demand** | Start a fresh plan in parallel. Run explicit searches, filters, result positions, named catalog targets and prepared file drags locally. Ask the decision model to confirm a default category or result position only when the instruction leaves it out. |

In **On demand**, the instruction below specifies both the category and the result number. A request to “open details” without a number asks the decision model to check the proposed default against the available ordinals, using that step from the plan. If the plan fails, any action that needs it stays blocked. A fully explicit task can complete independently. Missing, duplicate or changed targets still stop verification. To avoid all provider requests, run locally without authorizing a model task.

**Optional background tab.** In the dedicated Chrome for Testing profile, an explicit Apple US Accessories task in On demand mode may request public product data and load one product tab while searching. Use a fresh, signed-out profile. The extension checks the actual filtered list before switching. [Read about the limits and fallback](desktop.md#early-product-lookup-in-the-trial).

**Desktop.** Choose **Authorize one desktop task**, then **Open task panel**. With the browser connected, enter `Search Apple for iPhone, filter Accessories and open the first result`. Check the footer for **Models · Desktop ready** or **On demand · Desktop ready** and choose **Run with models**. The app checks the search results, the selected category and the product heading.

**Codex or another MCP client.** [Connect the trial's MCP executable](#optional-codex-or-mcp-connection). Select your mode and choose **Authorize one MCP task**. Keep the app running. Ask your client to call `reflexlab_shop` with these arguments and poll `reflexlab_status` using the returned `task_id`.

```json
{
  "goal": "Search Apple for iPhone, filter Accessories and open the first result",
  "models": "live"
}
```

**Finder to TextEdit.** [Prepare a drag](desktop.md#drag-files-from-finder-into-textedit) with **More → Prepare Finder drag…** in the task panel. In Alpha 2 Trial this works without Chrome. Choose a desktop or MCP authorization as above. For the panel, use **Run with models**. For `reflexlab_drag`, pass these arguments.

```json
{
  "goal": "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit.",
  "models": "live"
}
```

- Each authorization covers one accepted task from the selected client type. It expires after five minutes if unused. **Revoke authorization** or quit the app to cancel an unused authorization. A drag also needs its own prepared windows.
- MCP calls without `models` run locally and leave the authorization available. A live call without the matching authorization fails. MCP cannot select a mode, set a provider URL, supply a key or authorize itself.
- The local parser limits the task to supported searches and prepared drags. For model-assisted choices, the decision model picks a candidate using the corresponding planner instruction. Local checks enforce the requested action and verify the result before the next step. A model cannot add new actions, navigate to an arbitrary URL or choose a different file.
- In **Show local reports**, inspect `models.policy`, `models.planner_requests`, `models.decision_requests` and `steps[].decision.source`. Each step includes any blocking wait and result verification. A task can finish while the planner is still running. The helper saves its timing under `runs/planning/<task-id>.json` when the reply arrives. Keep the app open for that file. A late reply cannot restart the task or change its final report. [Recalculate the timing and intervention rates](benchmark.md#summarize-your-own-model-runs).

### Request limits and privacy

Each authorization permits **one planning request and up to three decisions**. Providers may charge you and retain submitted text. Practice sends a fixed example. Live tasks send a text goal built from your search terms, public labels, result number or prepared sample filenames. When called, the decision provider receives the corresponding planner instruction and candidate labels. Keep sensitive information out of your search and sample names. ReflexLab keeps screenshots, page HTML, browser history, file contents and the generated local paths on your Mac.

The app passes keys through a private pipe to the local helper and clears the fields on submission or when you leave. The helper holds the settings in memory for the authorized task. The app does not save keys to files, Keychain or reports, import CC Switch settings, follow API redirects or retry automatically. Clipboard history is outside the app. Stopping prevents further steps. A request already sent can still incur a charge. If a task stops, check the endpoint, account, model ID, format and quota before authorizing another attempt.

## Optional Codex or MCP connection

- With a compatible Codex CLI installed, choose **Codex → Add to Codex**. This registers `reflexlab-trial` in the default user configuration. Existing entries are preserved. Start a new Codex session and ask for `reflexlab_status`.
- If you use another client, a custom Codex home or an unrecognized CLI location, choose **Copy MCP executable path**. Use that file as a local stdio command with no arguments.
- The server exposes `reflexlab_shop`, `reflexlab_drag`, `reflexlab_status`, `reflexlab_pause`, `reflexlab_resume` and `reflexlab_stop`. Only the two task tools can use a [one-time authorization](#authorize-one-live-task) in Alpha 2. A client can see task state, including search terms, sample names, model timings and results. Apply your client's own data and usage policies.

## Troubleshooting and removal

- **Browser unavailable** — Confirm that both apps are in their final locations. In regular Chrome, check the extension, then click its toolbar icon to reconnect. If a different host is registered, use the dedicated testing browser. The trial refuses to replace a different registration.
- **Report a problem** — Include the macOS version, browser mode, sample instruction and observed step in a [GitHub issue](https://github.com/shiy08166-lab/ReflexLab/issues). Omit private queries, credentials, local paths, account details and unreviewed logs.
- **Disconnect** — If you registered the trial in Codex, remove only that entry in your client or run `codex mcp remove reflexlab-trial`. If you loaded the extension manually, remove it in Chrome. In Finder, use **Go → Go to Folder** to inspect `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/lab.reflexlab.desktop.json`. Remove that file only if it points to this trial's `reflexlab-regular-host`.
- **Remove the trial** — Quit the app and its test browser. Move **ReflexLab Trial** to the Trash. Review `~/Library/Application Support/ReflexLab Trial` for local task reports, search terms, browser configuration and the dedicated profile. You can keep or discard that folder. A source installation uses a separate folder named `ReflexLab`.

## Build and verify a candidate

Maintainers need an Apple Silicon Mac, Xcode Command Line Tools, Python 3.11 and enough space for the full runtime archive. Start from a clean checkout. The archive and wheel hashes are pinned in [trial_runtime.py](../desktop/trial_runtime.py) and [trial-requirements.txt](../desktop/trial-requirements.txt). The build copies an explicit list of project modules and bundled dependencies. It does not copy the builder's virtual environment.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install zstandard==0.25.0
mkdir -p build/trial-input/wheels
curl -fL 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.11.18%2B20261215-aarch64-apple-darwin-pgo%2Blto-full.tar.zst' -o build/trial-input/python-full.tar.zst
.venv/bin/python -m pip --isolated download --only-binary=:all: --require-hashes \
  -r desktop/trial-requirements.txt -d build/trial-input/wheels
.venv/bin/python -B -m desktop.build_trial --assets build/trial-input --out dist/alpha-2
(cd dist/alpha-2 && shasum -a 256 -c SHA256SUMS.txt)
```

Choose a new output directory for every build. Open the image read-only, copy the app to an empty location and eject the image. From the repository root, run the following with the path of the copy.

```sh
.venv/bin/python -B -m desktop.check_trial "/Applications/ReflexLab Trial.app"
```

The check validates the app signature, deployment targets, isolated runtime, driver startup, operation without Freefall, offline exercise, missing consent, invalid model settings, unconfigured browser, MCP tools and revocation of model access. It uses a temporary home. Also test the application window and browser connection on a clean Mac before wider distribution. The build produces a DMG, standalone HTML and checksums. It never tags, uploads or publishes a release.
