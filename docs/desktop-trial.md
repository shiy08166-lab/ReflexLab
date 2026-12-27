# Try ReflexLab Desktop on a Mac

**0.3.0 Alpha 1** targets Apple Silicon and macOS 14 or later. You can try the local exercise without Terminal, Python, a browser, an account or an API key. The interface supports English and Simplified Chinese.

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

**Only the Models tab uses provider credentials.** The publisher supplies no account, quota or API key. Offline practice, supported desktop controls and the MCP server work independently of this sample.

<img src="images/desktop-trial-models.png" width="420" alt="Empty model key fields with a separate consent box for a single run">

1. Open **Models** and enter your own [DeepSeek API key](https://api-docs.deepseek.com/). The planner uses `deepseek-flash`.
2. Choose [Qwen Token Plan](https://help.aliyun.com/en/model-studio/token-plan-decision-model) and enter your plan key, or choose [Beijing workspace](https://help.aliyun.com/zh/model-studio/decision-model-api) and enter both your workspace ID and its key. Your account needs access to `decision-model`. Do not paste an endpoint URL into the workspace field.
3. Review the usage limit, check the consent box, then choose **Run once with my keys**. Each run can use **one DeepSeek request and up to three Qwen requests**. Your providers may charge you. Stopping cannot undo a request that has already arrived.

The planner receives a fixed practice task about appearance, spacing and a weekly summary. The decision model receives the generated step text and sample labels. No screenshots, local files, browser history or desktop task contents go into this exercise. The app clears the fields on submission or when leaving the panel. It passes the values through a private pipe to a temporary process. It does not save them to files, Keychain or reports, import CC Switch settings or retry automatically. Clipboard history and provider retention are outside the app.

If the sample fails, check both accounts, region, model access and quota before spending more. The desktop app does not support arbitrary endpoints or substitute providers for this demo. The [benchmark CLI](../README.md#first-run) has separate configuration.

## Optional Codex or MCP connection

- With a compatible Codex CLI installed, choose **Codex → Add to Codex**. This registers `reflexlab-trial` in the default user configuration. Existing entries are preserved. Start a new Codex session and ask for `reflexlab_status`.
- If you use another client, a custom Codex home or an unrecognized CLI location, choose **Copy MCP executable path**. Use that file as a local stdio command with no arguments.
- The server exposes `reflexlab_shop`, `reflexlab_drag`, `reflexlab_status`, `reflexlab_pause`, `reflexlab_resume` and `reflexlab_stop`. It cannot start the paid sample. A client can see task state, including search terms and results. Apply your client's own data and usage policies.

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
.venv/bin/python -B -m desktop.build_trial --assets build/trial-input --out dist/alpha-1
(cd dist/alpha-1 && shasum -a 256 -c SHA256SUMS.txt)
```

Choose a new output directory for every build. Open the image read-only, copy the app to an empty location and eject the image. From the repository root, run the following with the path of the copy.

```sh
.venv/bin/python -B -m desktop.check_trial "/Applications/ReflexLab Trial.app"
```

The check validates the app signature, deployment targets, isolated runtime, driver startup, offline exercise, missing consent, unconfigured browser and MCP tools. It uses a temporary home. Also test the application window and browser connection on a clean Mac before wider distribution. The build produces a DMG, standalone HTML and checksums. It never tags, uploads or publishes a release.
