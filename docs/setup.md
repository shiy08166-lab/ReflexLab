# Installation and configuration

Start with the virtual environment in the [quick start](../README.md). Run the commands below from the repository root. Reinstall after source edits or use `python -m pip install -e .` during development.

## Desktop alpha

For the packaged Mac app, use the [trial guide](desktop-trial.md). The desktop app needs no Freefall installation or API keys for local exercises, searches, drags or MCP. The [Models tab](desktop-trial.md#optional-cloud-sample) has separate settings for practice. The Alpha 2 source preview also supports [one live task at a time](desktop-trial.md#authorize-one-live-task) from the desktop panel or MCP. For a source installation of the menu bar app, see the [Desktop guide](desktop.md). The instructions below cover the benchmark CLI.

## Local mode

Run `reflexlab bench` first. JSON reports go to a timestamped file in `reports/`. Pass a new path with `--out`. Existing files are never overwritten. Use `reflexlab bench --help` for supported flags.

## Cloud mode

Install with `python -m pip install '.[cloud]'`. Use an account with DeepSeek Flash access and a standard, metered Beijing Qwen decision-model key. A subscription alone may not enable this endpoint. The [example](../.env.example) lists the two variable names. The CLI does not load files or read a credential manager.

For an interactive Bash shell, these commands keep the values out of command history. On macOS start `bash` first if your shell is zsh.

~~~bash
read -rsp 'DeepSeek key: ' DEEPSEEK_API_KEY
echo
read -rsp 'Qwen key: ' QWEN_API_KEY
echo
export DEEPSEEK_API_KEY QWEN_API_KEY
reflexlab bench --cloud
unset DEEPSEEK_API_KEY QWEN_API_KEY
~~~

Keep the variables exported while running any other cloud examples. A single fixture repeat attempts up to four plans, twelve decisions and twelve fallback requests. The hard limit is 80 requests per provider per invocation. Providers can charge for requests. No automatic HTTP retries. Synthetic goals and labels go to the selected providers. Sanmin cloud mode can send public book titles and control labels. No screenshot upload. Missing credentials stop cloud mode. Check model access, billing and region on request errors.

## Real macOS clicks

The [native fixture](../reflexlab/native.py) uses [Freefall](https://github.com/walidboulanouar/freefall) to execute and time clicks with its Quartz backend. Only the native CLI runs below require this installation.

Use a dedicated environment, one display and a visible desktop. Review the pinned upstream source before installing. Git and a macOS Python with PyObjC support are required.

~~~sh
python -m pip install '.[mac,cloud]'
python -m pip install 'freefall @ git+https://github.com/walidboulanouar/freefall.git@67d375713405aab12cea4bc5eadab121d822af71'
python -c 'from reflexlab.native import AXFixture'
reflexlab bench native --live
~~~

Grant Accessibility to your actual launcher under System Settings → Privacy & Security → Accessibility. Restart it if necessary. The AX fixture needs no screen recording. Keep the test window unobstructed. Do not move it or switch apps. Escape stops at the next event pump, which can be delayed by a model request. Use Ctrl+C to interrupt. The guard checks process, key window, bounds, target and event type. Avoid running alongside sensitive apps.

After the local click test, set the two variables above and run `reflexlab bench native --live --cloud --repeats 1`. The fixture contains only synthetic labels. Real clicks are disabled without the explicit live flag.

## Browser mode

Install `python -m pip install '.[web]'` and run `python -m playwright install chromium`. Linux hosts may also need the browser's system dependencies. To use preinstalled Chrome add `--browser chrome`.

~~~sh
reflexlab bench web --site books
reflexlab bench web --site apple-us
reflexlab bench web --site sanmin
reflexlab bench web --site sanmin --warm
~~~

The first two routes use local rules. Install both extras with `python -m pip install '.[web,cloud]'` to enable `--cloud` on Sanmin. This starts Flash planning alongside search and calls Qwen only when the local choice is ambiguous. Sanmin uses a Chinese-language catalog. Its four queries are Python, Excel, Java and Linux.

If a site changes layout, requires sign-in or presents an access challenge, treat the result as a failed or unavailable run. Do not bypass the challenge. Use the offline fixture for routine development.
