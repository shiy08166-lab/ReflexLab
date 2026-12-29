"""Windows CI. Real window widgets, extension, stdio host and local HTML only."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk

from playwright.sync_api import sync_playwright

from desktop.windows.host import desktop, register
from desktop.windows.smoke import unpack
from desktop.windows.strings import LANGUAGES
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


def verify(engine, app, home, **browser_options):
    served = set()

    def route(r):
        url = r.request.url
        if url not in PAGES:
            return r.abort()
        served.add(url)
        r.fulfill(status=200, content_type="text/html; charset=utf-8", body=PAGES[url])

    with sync_playwright() as driver:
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
