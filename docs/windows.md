# ReflexLab Desktop for Windows

The portable x64 preview runs a local offline test and read-only Chrome tasks on Apple US and Sanmin. After the initial setup, you can [ask Codex directly](#ask-codex-to-run-a-task) with the panel closed. No Python installation, Freefall service or API key is required to use the packaged app. The Mac native pointer, Finder drag, named catalogs and 3D experiments are outside this preview.

## First run

1. In the pull request checks, open **Windows desktop preview** and download the **ReflexLab-Windows-x64-preview** artifact from a successful run. This is an unsigned test build with no public Release tag. The artifact expires after 14 days. You can also build from source below.
2. Extract the artifact to find the portable ZIP and its `.sha256` file. Compare the first value in the checksum file with this PowerShell command before extracting the inner ZIP.

   ```powershell
   Get-FileHash .\ReflexLab-Windows-x64-preview.zip -Algorithm SHA256
   ```

3. Extract the **whole** inner ZIP into a stable folder that you own. Keep both executables, `_internal` and `extension` together. Open **Windows-Check.html** next to **README.txt** for the offline checklist. The page shows the PR head revision in CI builds. You can also open it from **Connections → Open Windows checklist**. Run **ReflexLab.exe** as a normal user. If Windows blocks the file, leave protections in place. Review the source and build locally.
4. Choose **Offline test**. Expect **4/4 tasks and 12/12 steps verified**. This uses in-memory examples and does not open a website.
5. Use the language menu in the upper right. English is the default. Changing the menu updates built-in examples and preserves edited search text. While the app runs, **Ctrl+Alt+Space** brings the task window forward if the shortcut is available. Use **Ctrl+Enter** on the Task tab to start.

## Connect Chrome

1. Close Chrome and choose **Connections → Register bridge**. This writes a [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) manifest under `%LOCALAPPDATA%\ReflexLab` and its location under `HKCU\Software\Google\Chrome\NativeMessagingHosts\lab.reflexlab.desktop`. The bridge accepts the bundled extension's ID. Registration is per user and refuses to replace a different installation.
2. Use **Copy extension path**. In a separate Chrome test profile, open `chrome://extensions`, turn on **Developer mode**, select **Load unpacked** and choose the copied `extension` folder. Review access to the two stores before enabling it. Only enable one copy of the extension at a time.
3. Wait for **Chrome connected**. If needed, click the extension's toolbar icon to reconnect. Both the window and MCP need an open browser with the extension running.
4. Choose **Apple US** or **Sanmin**, edit the query and choose **Run in Chrome**. A new tab opens. Search, filter and detail are timed through verification. The tab stays open for inspection. **Pause** holds the next action and **Stop** cancels remaining work. A navigation already sent may finish. Stop if a site asks for sign-in or human verification.

### Examples

Use any supported instruction language regardless of the interface language. A short search can omit the filter and detail steps. Use positions 1–10. The examples below select the first Apple accessory or the second Traditional Chinese book.

| Language | Instruction |
| --- | --- |
| English | Search Apple for iPhone, filter Accessories and open the first result |
| 简体中文 | 在三民书局搜索 Python，筛选繁体书，打开第 2 本 |
| 繁體中文 | 在蘋果官網搜尋 iPhone，篩選配件，打開第一項 |
| 日本語 | 三民書局で「Python」を検索し、繁体字の本で絞り込み、2番目の結果を開く |
| Español | Busca iPhone en Apple, filtra por accesorios y abre el primer resultado |

Instructions use bounded search patterns. They do not translate the store itself. The page must contain the requested filter and enough visible results. A detail page must match the selected address and heading. Purchases, form submission, arbitrary URLs and OS-wide mouse control are unavailable.

## Ask Codex to run a task

Use a Windows-native Codex client on the same machine and user account as Chrome. The setup only registers a server with Codex. It does not install Codex, change approvals or disable other agent tools.

1. After [connecting Chrome](#connect-chrome), open **Codex MCP → Add to Codex**. This checks the packaged bridge and adds `reflexlab-windows` to the user’s `%USERPROFILE%\.codex\config.toml` (or the absolute `CODEX_HOME` directory). It configures `ReflexLabBridge.exe --mcp` over local stdio and passes through `LOCALAPPDATA` so the bridge finds the same task directory as Chrome. No terminal, admin access, provider key or Python installation is needed.
2. **Check connection** checks the registration for this folder, starts a fresh bridge, verifies the five tools and calls `reflexlab_status`. The Chrome row also checks the per-user native messaging registration. This test opens no store pages and starts no tasks. A successful check cannot tell whether a running client has loaded the entry.
3. After setup, restart Codex and start a new local chat. If you have the CLI, `codex mcp get reflexlab-windows` should show the enabled server, the bridge in this folder and `--mcp`. That confirms registration only. Check `/mcp` where available and use **Copy test prompt** for a real tool call. See the [Codex MCP guide](https://developers.openai.com/codex/mcp/). Keep Chrome connected. You may close the ReflexLab window for local MCP use. For example, send this request once.

   > Use only reflexlab-windows MCP. Call reflexlab_status first. If unavailable, disconnected or busy, stop and report why. Do not use Computer Use, scripts, simulated input, a separate stdio client or external browser automation. Call reflexlab_shop once with the following goal, omit models and poll reflexlab_status with the returned id as task_id until the task ends.
   >
   > Search Apple for iPhone, filter Accessories and open the first result

4. Check the agent’s tool history for `reflexlab_shop` and `reflexlab_status` for that task ID. Match both calls to the same local report ID. A successful report has `source="mcp"`, `phase="done"` and verified actions `search → filter → open` in order. A direct stdio test also produces `source="mcp"`, so the report alone cannot identify Codex. The local path has no `models` field. Your agent may use its own allowance. ReflexLab cannot control a separate agent’s choice of tools. If a tool is unavailable or another tool takes over, stop and record it separately.

Only one task can run at a time. Use `reflexlab_pause`, `reflexlab_resume` and `reflexlab_stop` with the same task ID. MCP cannot set provider URLs or keys.

**Troubleshooting.** Recheck after reconnecting the extension. Adding the same server twice is safe. A different, disabled or edited configuration is left alone. If you have an older copy, remove its entries from that copy before changing folders. If you manage the server manually, review the PowerShell command in **Codex MCP → Copy command** before using the Codex CLI. For another MCP client, set the absolute bridge executable and the single `--mcp` argument separately.

## Check a physical Windows machine

- Record the Windows version, Chrome major version and display scale. Try the task window at your usual scale, then check the longest labels in Spanish and Japanese. Edit the query and switch languages. Your edit should stay in place after switching.
- Use one clean test profile. Start with local mode, run both examples in each of the five languages, then separately check Pause, Resume and Stop. An intentional stop belongs in a controls test, outside the scored runs. Check that a new task works afterward.
- For timing, keep the same profile, window and network. Use the exact English Apple instruction above with local decisions for all six attempts. Alternate **Desktop → MCP** three times. For Desktop, use the packaged **ReflexLab.exe → Task → Run in Chrome** button yourself and check `source="desktop"`. Do not drive the panel from source, simulate input, run an external browser driver or make direct stdio calls during the formal test. Use the agent prompt only for MCP attempts. Wait for each verified completion to appear on the panel before starting the next task. Count a failed first attempt even if a retry succeeds. Keep the first pair separate from warm repeats. Record the client, completed tasks, per-step mean, nearest-rank P95 and full task time. Keep search, filtering and detail times separate as well.
- A three-step Apple task finishes only after the selected product heading is verified. Report any sign-in or verification page as a blocked attempt. Keep raw reports local. Share aggregate numbers without titles, paths, account data or keys.
- Select all six raw reports at once in **Windows-Check.html**. The page sorts by creation time, checks for three alternating local pairs and can export a summary without the queries, paths, timestamps, IDs or product titles. It uses the stored plan to match the Apple example, so check the actual wording and tool trace separately. No files are uploaded. Record any attempts without a report by hand.
- Failures and stops count toward attempts. Compute step statistics on successful tasks, sorted from fastest to slowest. P95 is item `ceil(0.95 × n)`, counting from one. For nine steps it is the maximum. The sample target requires every attempt to succeed and both the mean and P95 for each client to be at most 178 ms. Both clients use the same engine clock. `total_ms` starts after the engine accepts the request, before parsing, and ends after final verification. Each `steps[].elapsed_ms` runs from that start or the previous verification through the current verification, including page loads. Typing, browser startup, agent reasoning, MCP startup, polling after completion and rendering the answer are outside this clock. Record wall time separately if needed.
- These measurements use the standard browser path. The separate experimental detail preloader and the existing Mac benchmark are different configurations.

## Optional models

All decisions are local by default. A web search still sends the query to the selected store. No provider account is included.

1. Open **Models**. The prefilled pair is DeepSeek Flash and Qwen `decision-model` with the Token Plan endpoint. You can change either role independently. Review the full URL, model ID and billing for each role before entering its API key. Editing a URL clears its key.
2. Use a trusted HTTPS endpoint ending in `/chat/completions` or `/v1` for a compatible chat service. For a System One decision service, use the full `/systemone` URL. Keyless local HTTP is limited to loopback. Never put a key in the URL.
3. Keep **Plan asynchronously** selected for local decisions with a background planner and decision requests on demand. Clear it for the serial model path. Search terms, categories, candidate titles and positions may go to the selected providers. Calls may cost money.
4. Choose **Desktop** or **Codex MCP**, then **Allow one task**. Keep the app open. The grant expires after five minutes or one accepted model task. Choose **Revoke** to cancel an unused grant. For Desktop, check the **Run with models** button. MCP must explicitly request `models="live"`. The window clears both key fields after the authorization attempt. Keys are kept in process memory and excluded from reports, command arguments and MCP configuration.

## Local data and removal

**Open reports** shows `%LOCALAPPDATA%\ReflexLab\runs`. The UTF-8 JSON files can contain queries, selected titles, product paths, timings and counts of model calls. Treat them as private. The app also keeps current task state, the language preference and control files under the parent folder.

Before moving or removing the preview, finish active tasks. Choose **Codex MCP → Remove from Codex** and confirm. This only removes an unchanged entry created by this copy. Manage manual entries in Codex. Close the agent, remove the extension from the test profile and close Chrome. Choose **Connections → Remove bridge**, then quit the window. Back up any reports you want to keep before removing local data.

## Build and check

From the repository root in PowerShell with x64 Python 3.11 including Tcl/Tk, use an isolated environment.

```powershell
py -3.11 -m venv .venv-windows
.\.venv-windows\Scripts\python.exe -m pip install --only-binary=:all: --require-hashes -r desktop/windows/requirements.txt
.\.venv-windows\Scripts\python.exe -m unittest discover -s tests -p test_windows.py -v
.\.venv-windows\Scripts\python.exe -m desktop.windows.build
.\.venv-windows\Scripts\python.exe -m desktop.windows.smoke --packaged
```

The ZIP and checksum are written to `dist`. The smoke test opens and closes the extracted app and connects two real bridge processes using fixture messages in a temporary folder. Windows CI also checks the user registration and [loads the extension in Chromium](https://playwright.dev/python/docs/chrome-extensions) with intercepted local HTML for both stores and all five languages. It registers MCP in a temporary Codex home, runs three Desktop → MCP pairs with the command read from that configuration, checks the offline summary and verifies that removal preserves the original settings. CI uses a local MCP client and does not launch Codex or a model. These are functional checks. Live-store latency and success rates require separate measurements.
