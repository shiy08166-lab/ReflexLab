"""Windows CI. Real window widgets, extension, stdio host and local HTML only."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
import tomllib
from unittest.mock import patch

from playwright.sync_api import expect, sync_playwright

from desktop.windows import codex
from desktop.windows.host import BRIDGE, desktop, register
from desktop.windows.smoke import call, process, request, unpack
from desktop.windows.strings import LANGUAGES, STRINGS
from desktop.windows.ui import Panel

PAGES = {
    "https://www.apple.com/us/search/iPhone": """
        <button role="tab" aria-selected="false"
            onclick="this.setAttribute('aria-selected','true')">Accessories</button>
        <div class="rf-accessories-section-results"><div class="rf-producttile-name">
        <a href="/shop/product/TEST1">Sample case</a></div></div>""",
    "https://www.apple.com/shop/product/TEST1": "<h1>Sample case</h1>",
    "https://www.sanmin.com.tw/search?k=Python": """
        <div class="Facets 商品類型"><a href="/search?k=Python&pt=t">繁體書</a></div>""",
    "https://www.sanmin.com.tw/search?k=Python&pt=t": """
        <div class="Facets 商品類型"><div class="active">
        <a href="/search?k=Python&pt=t">繁體書</a></div></div>
        <div class="ProductView"><div class="sProduct"><div class="Title">
        <a href="/product/index/123"><h3>Book A</h3></a>
        <a href="/product/index/456"><h3>測試書 B</h3></a></div></div></div>""",
    "https://www.sanmin.com.tw/product/index/456": "<h1>測試書 B</h1>",
}


def verify_codex(panel, wait_for, app, home):
    """Exercise the actual buttons against an isolated, pre-existing config."""
    panel.tabs.select(panel.pages["codexTab"])
    config = home / "codex" / "config.toml"
    assert codex.config_file() == config
    config.parent.mkdir()
    initial = b"# Preserve my settings\r\n[features]\r\n"
    config.write_bytes(initial)
    for button in (panel.install, panel.install, panel.recheck):
        button.invoke()
        wait_for(lambda: not panel.checking)
        assert panel.diagnostics == ("configured", "toolsReady", "connected"), (
            panel.diagnostics
        )
        assert config.read_bytes().startswith(initial)
    assert not (panel.engine.root / "runs").exists()
    command = tomllib.loads(config.read_text(encoding="utf-8"))["mcp_servers"][
        codex.SERVER
    ]
    assert command == {
        "command": str(app / BRIDGE),
        "args": ["--mcp"],
        "env_vars": ["LOCALAPPDATA"],
        "startup_timeout_sec": 20,
    }
    print(
        "Verified one-click setup, repeat install and all three connection checks",
        flush=True,
    )
    return [command["command"], *command["args"]]


def verify_pairs(panel, wait_for, command, home):
    """Launch the command from the generated TOML, with no agent or paid provider."""
    reports = []
    panel.chooser.current(0)
    panel.switch()
    panel.tabs.select(panel.pages["task"])
    with process(command, home) as client:
        request(client, "initialize", protocolVersion="2025-06-18")
        assert call(client, "status")["connected"]
        for _ in range(3):
            panel.example("apple")
            panel.launch.invoke()
            assert (
                panel.state["phase"] == "running" and panel.state["source"] == "desktop"
            )
            wait_for(lambda: panel.state["phase"] != "running")
            first = panel.state
            assert first["phase"] == "done" and first["source"] == "desktop", (
                first["phase"],
                first["source"],
                first.get("error"),
            )
            run = call(client, "shop", goal=STRINGS["en"]["apple"])
            assert run["phase"] == "running" and run["source"] == "mcp"

            def finished():
                status = call(client, "status", task_id=run["id"])
                return status["phase"] != "running"

            wait_for(finished)
            second = call(client, "status", task_id=run["id"])
            assert second["id"] == run["id"] and second["phase"] == "done"
            # The window polls independently. Wait for the same completion
            # before invoking its button again, even if the tool was faster.
            wait_for(
                lambda: panel.state.get("id") == run["id"]
                and panel.state["phase"] == "done"
            )
            for state in (first, second):
                assert "models" not in state
                assert [step["action"] for step in state["steps"]] == [
                    "search",
                    "filter",
                    "open",
                ]
                reports.append(panel.engine.root / "runs" / (state["id"] + ".json"))
    print("Verified three local Desktop → MCP pairs in Chrome", flush=True)
    return reports


def verify_checklist(ctx, app, reports):
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(error))
    page.goto((app / codex.CHECKLIST).as_uri())
    for i, locale in enumerate(LANGUAGES):
        page.locator("#language").select_option(index=i)
        assert page.locator("html").get_attribute("lang") == locale
        assert page.locator("h1").inner_text().strip()
    page.locator("#files").set_input_files(list(reversed(reports)))
    save = page.locator("#save")
    expect(save).to_be_enabled()
    with page.expect_download() as info:
        save.click()
    data = info.value.path().read_text(encoding="utf-8")
    result = json.loads(data)
    assert not errors and result["ordered_local_pairs"]
    assert all(p.stem not in data for p in reports)
    assert len(result["groups"]) == 2 and len(result["segments"]) == 4
    for group in result["groups"]:
        assert group["completed"] == group["attempts"] == 3
        assert group["verified_steps"] == 9 and group["policy"] == "local"
        assert group["planning_requests"] == group["decision_requests"] == 0
    page.locator("#clear").click()
    assert save.is_disabled()
    page.close()
    print(
        "Verified the offline checklist, chronological import and redacted summary",
        flush=True,
    )


def verify(engine, app, home, **browser_options):
    served = set()

    def route(r):
        url = r.request.url
        if url == (app / codex.CHECKLIST).as_uri():
            return r.continue_()
        if url not in PAGES:
            return r.abort()
        served.add(url)
        r.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGES[url])

    with (
        patch.dict(os.environ, CODEX_HOME=str(home / "codex")),
        sync_playwright() as driver,
    ):
        ext = app / "extension"
        ctx = driver.chromium.launch_persistent_context(
            str(home / "Browser"),
            headless=True,
            env=dict(os.environ, LOCALAPPDATA=str(home)),
            ignore_default_args=["--disable-extensions"],
            args=[
                f"--load-extension={ext}",
                f"--disable-extensions-except={ext}",
                "--disable-background-networking",
                "--host-resolver-rules=MAP * ~NOTFOUND",
            ],
            **browser_options,
        )
        window = tk.Tk()
        panel = Panel(window, engine, app)
        window.geometry("840x640")
        try:
            ctx.route("**/*", route)

            def wait_for(predicate):
                for _ in range(440):
                    window.update()
                    if predicate():
                        return
                    ctx.pages[0].wait_for_timeout(50)
                for worker in ctx.service_workers:
                    print(
                        "Extension status",
                        worker.evaluate(
                            "async () => [chrome.runtime.id, await chrome.action.getTitle({})]"
                        ),
                    )
                raise TimeoutError(
                    f"Chrome step timed out at {panel.state.get('phase')}"
                )

            wait_for(lambda: panel.state.get("connected"))
            command = verify_codex(panel, wait_for, app, home)
            panel.demo.invoke()
            key, summary = panel.notice
            assert key == "tested" and (summary["passed"], summary["verified"]) == (
                4,
                12,
            )
            secret = panel.fields["planner"][2]
            secret.set("test-only")
            panel.fields["planner"][0].set("http://localhost:8000/v1")
            assert not secret.get()
            for i, locale in enumerate(LANGUAGES):
                panel.chooser.current(i)
                panel.switch()
                for page in panel.pages.values():
                    panel.tabs.select(page)
                    window.update()
                panel.tabs.select(panel.pages["task"])
                for store, label in (("apple", "Sample case"), ("sanmin", "測試書 B")):
                    panel.example(store)
                    panel.launch.invoke()
                    assert panel.state["phase"] == "running", panel.notice[0]
                    wait_for(lambda: panel.state["phase"] != "running")
                    state = panel.state
                    assert state["phase"] == "done", state.get("error")
                    assert (
                        len(state["steps"]) == 3
                        and state["steps"][-1]["label"] == label
                    )
                    assert "models" not in state
                print(locale, "both browser tasks verified", flush=True)
            assert served == set(PAGES)
            reports = verify_pairs(panel, wait_for, command, home)
            assert codex.configuration(app, "remove") == "configRemoved"
            assert (
                codex.config_file().read_bytes()
                == b"# Preserve my settings\r\n[features]\r\n"
            )
            verify_checklist(ctx, app, reports)
        finally:
            ctx.close()
            panel.shortcut.close()
            window.after_cancel(panel.timer)
            window.destroy()


if __name__ == "__main__":
    if os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit(
            "This registration test is intended for a disposable Windows runner."
        )
    with TemporaryDirectory() as temp:
        home = Path(temp)
        app = unpack(home / "bundle")
        engine = desktop(home / "ReflexLab")
        register(engine, app)
        try:
            verify(engine, app, home, channel="chromium")
        finally:
            for _ in range(40):
                if not engine.online():
                    break
                time.sleep(0.1)
            register(engine, app, remove=True)
