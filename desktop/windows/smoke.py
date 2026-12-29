"""Run the real bridge processes against local Chrome protocol fixtures, offline."""

import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile

from desktop.windows.build import NAME, OUTPUT, checklist
from desktop.windows.codex import CHECKLIST, probe
from desktop.windows.host import BRIDGE, ORIGIN, desktop
from desktop.windows.strings import STRINGS
from reflexlab.desktop_bridge import read_native


@contextmanager
def process(command, home):
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=dict(os.environ, LOCALAPPDATA=str(home)),
    ) as child:
        try:
            yield child
        finally:
            child.stdin.close()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                raise
            assert child.returncode == 0, "Bridge did not exit cleanly"


def request(child, method, **params):
    msg = dict(jsonrpc="2.0", id=1, method=method, params=params)
    child.stdin.write(json.dumps(msg, ensure_ascii=False).encode("utf-8") + b"\n")
    child.stdin.flush()
    response = json.loads(child.stdout.readline())
    assert response["id"] == 1 and not response.get("error"), response
    return response["result"]


def call(child, name, **arguments):
    result = request(child, "tools/call", name="reflexlab_" + name, arguments=arguments)
    assert not result["isError"], result["content"][0]["text"]
    return json.loads(result["content"][0]["text"])


def receipt(child, command, observation):
    data = json.dumps(
        dict(id=command["id"], index=command["index"], observation=observation),
        ensure_ascii=False,
    ).encode("utf-8")
    # Split both the header and a multibyte payload across pipe writes.
    frame = struct.pack("<I", len(data)) + data
    for block in (frame[:2], frame[2:15], frame[15:]):
        child.stdin.write(block)
        child.stdin.flush()
    return read_native(child.stdout)


def task(client, browser, store, goal):
    apple = store == "apple"
    category = "Accessories" if apple else "繁體書"
    base = "https://www.apple.com" if apple else "https://www.sanmin.com.tw"
    search = base + ("/us/search/iPhone" if apple else "/search?k=Python")
    product = base + ("/shop/product/DEMO" if apple else "/product/index/456")
    title = "USB-C · アダプタ" if apple else "Python 入門"
    target = dict(url=product, title=title)
    items = (
        [target]
        if apple
        else [dict(url=base + "/product/index/123", title="Other"), target]
    )

    run = call(client, "shop", goal=goal)
    assert run["phase"] == "running" and run["source"] == "mcp" and "models" not in run
    task_id = run["id"]
    command = read_native(browser.stdout)
    assert (
        command["index"] == 0
        and command["id"] == task_id
        and command["search"] == search
    )
    command = receipt(browser, command, dict(url=search, categories=[category]))
    assert command["index"] == 1 and command["category"] == category
    command = receipt(
        browser,
        command,
        dict(
            url=search + ("" if apple else "&pt=t"), selected=category, products=items
        ),
    )
    assert (
        command["index"] == 2
        and command["target"] == product
        and command["title"] == title
    )
    assert receipt(browser, command, target) == {"phase": "idle"}
    state = call(client, "status", task_id=task_id)
    assert state["phase"] == "done" and state["latency"]["n"] == 3
    assert state["steps"][-1]["label"] == title and state["total_ms"] > 0


def exercise(bridge, home):
    with (
        process(bridge + [ORIGIN, "--parent-window=0"], home) as browser,
        process(bridge + ["--mcp"], home) as client,
    ):
        assert read_native(browser.stdout) == {"phase": "idle"}
        request(client, "initialize", protocolVersion="2025-06-18")
        tools = request(client, "tools/list")["tools"]
        assert {x["name"] for x in tools} == {
            "reflexlab_" + s for s in ("shop", "status", "stop", "pause", "resume")
        }
        for locale, labels in STRINGS.items():
            for store in ("apple", "sanmin"):
                task(client, browser, store, labels[store])
            print(locale, "2 shopping tasks verified", flush=True)
        run = call(client, "shop", goal=STRINGS["ja"]["apple"])
        assert read_native(browser.stdout)["phase"] == "running"
        for action, phase in (
            ("pause", "paused"),
            ("resume", "running"),
            ("stop", "idle"),
        ):
            call(client, action, task_id=run["id"])
            assert read_native(browser.stdout)["phase"] == phase
        assert call(client, "status", task_id=run["id"])["phase"] == "stopped"
    reports = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in (home / "ReflexLab/runs").glob("*.json")
    ]
    assert len(reports) == 11 and sum(r["phase"] == "done" for r in reports) == 10
    print("10/10 fixture tasks, 30/30 verified actions and one intentional stop")


def window(exe, home):
    """Confirm the packaged window belongs to this process, then close it normally."""
    from ctypes import wintypes

    user = ctypes.windll.user32
    user.FindWindowW.restype = wintypes.HWND
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, wintypes.LPDWORD]
    user.PostMessageW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    proc = subprocess.Popen([exe], env=dict(os.environ, LOCALAPPDATA=str(home)))
    try:
        end = time.monotonic() + 20
        while time.monotonic() < end and proc.poll() is None:
            hwnd = user.FindWindowW(None, "ReflexLab Desktop")
            pid = wintypes.DWORD()
            if (
                hwnd
                and user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                and pid.value == proc.pid
            ):
                assert user.PostMessageW(hwnd, 0x10, 0, 0)
                assert proc.wait(timeout=10) == 0
                print("Packaged window opened and closed")
                return
            time.sleep(0.2)
        raise AssertionError("The packaged desktop window did not open")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def unpack(folder):
    archive = OUTPUT / (NAME + ".zip")
    sha = (OUTPUT / (NAME + ".sha256")).read_text(encoding="ascii").split()
    assert sha == [hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name]
    with ZipFile(archive) as package:
        package.extractall(folder)
    app = folder / "ReflexLab"
    for name in (
        "ReflexLab.exe",
        BRIDGE,
        "extension/manifest.json",
        "extension/worker.js",
        "LICENSE",
        "README.txt",
        CHECKLIST,
    ):
        assert (app / name).is_file(), name
    assert (app / CHECKLIST).read_text(encoding="utf-8") == checklist()
    return app


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--packaged", action="store_true")
    with TemporaryDirectory() as temp:
        root = Path(temp) / "ReflexLab's 検証 测试"
        root.mkdir()
        if args.parse_args().packaged:
            app = unpack(root / "bundle")
            window(app / "ReflexLab.exe", root)
            assert probe(desktop(root / "ReflexLab"), app) is False
            print(
                "Verified offline checklist, MCP handshake, five tools and disconnected Chrome"
            )
            exercise([app / BRIDGE], root)
        else:
            exercise([sys.executable, "-m", "desktop.windows.entry"], root)
