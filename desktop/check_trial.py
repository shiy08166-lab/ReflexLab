"""Verify a copied trial app in an empty temporary home. No live model requests."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from desktop.build_trial import check_bundle
from reflexlab.desktop_bridge import VERSION


def require(ok, label):
    if not ok:
        raise ValueError(label)


def check_targets(app):
    files = [
        path
        for path in (app / "Contents").rglob("*")
        if path.is_file()
        and (
            path.suffix in {".dylib", ".so"}
            or path.name in {"ReflexLab", "ReflexLabVision", "node", "python3.11"}
        )
    ]
    if not files:
        raise ValueError("Missing Mach-O files")
    for file in files:
        result = subprocess.check_output(["/usr/bin/otool", "-l", file], text=True)
        versions = re.findall(r"\bminos\s+(\d+)\.(\d+)", result)
        require(
            versions and all((int(m), int(n)) <= (14, 0) for m, n in versions),
            f"Check minimum macOS version of {file.name}",
        )
    return len(files)


IMPORTS = """
import importlib.util
import sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + '/packages']
import AppKit, ApplicationServices, Quartz, httpx
from reflexlab import desktop_catalog, live_models, mac_drag, trial_models
assert importlib.util.find_spec('freefall') is None
from playwright.sync_api import sync_playwright
with sync_playwright() as driver:
    assert driver.chromium.name == "chromium"
"""


def check(app):
    check_bundle(app)
    resources = app / "Contents/Resources"
    report = {"macos_target_checks": check_targets(app)}
    with tempfile.TemporaryDirectory(prefix="trial check ") as folder:
        env = {
            "HOME": folder,
            "CFFIXED_USER_HOME": folder,
            "TMPDIR": folder + "/",
            "LANG": "en_US.UTF-8",
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        }

        def execute(program, *args, data="", code=0):
            child = subprocess.run(
                [resources / program, *args],
                text=True,
                capture_output=True,
                input=data,
                cwd=folder,
                env=env,
                timeout=30,
            )
            require(child.returncode == code, f"Unexpected exit from {program}")
            return child.stdout

        def ask(name, *messages):
            payload = "".join(json.dumps(msg) + "\n" for msg in messages)
            return [
                json.loads(line)
                for line in execute("reflexlab-" + name, data=payload).splitlines()
            ]

        execute("runtime/bin/python3.11", "-I", "-S", "-B", "-c", IMPORTS, resources)
        report.update(driver_started=True, standalone_without_freefall=True)
        (demo,) = ask("setup", {"method": "offline"})
        require(
            demo["result"] == "local"
            and demo["total"] == demo["passed"] == 4
            and demo["verified"] == demo["steps"] == 12,
            "Offline sample",
        )
        report["offline"] = demo
        require(
            ask("setup", {"method": "cloud"}) == [{"result": "cloudFailed"}],
            "Missing consent",
        )
        for role, status in (("planner", "badPlanner"), ("decision", "badDecision")):
            request = dict(
                method="cloud",
                consent="one-sample",
                planner="chat",
                plannerModel="local",
                plannerURL="http://127.0.0.1/v1",
                decision="chat",
                decisionModel="local",
                decisionURL="http://127.0.0.1/v1",
            )
            request[role + "URL"] = ""
            require(ask("setup", request) == [{"result": status}], "Invalid " + role)
        report["invalid_model_pair_blocked"] = True
        state, rejected = ask(
            "ui",
            {"method": "status"},
            {"method": "run", "goal": "Search Apple for iPhone"},
        )
        require(
            state["phase"] == "idle"
            and not state["connected"]
            and not state["catalog_available"],
            "Clean profile",
        )
        require("Trial setup" in rejected.get("rejected", ""), "Unconfigured browser")
        # Verify the private authorization path without dispatching a task.
        authorize = dict(
            method="arm_models",
            policy="adaptive",
            consent="one-task",
            planner="chat",
            plannerModel="local",
            plannerURL="http://127.0.0.1/v1",
            decision="systemone",
            decisionModel="local",
            decisionURL="http://127.0.0.1/v1",
        ) | {"for": "mcp"}
        armed, revoked = ask("ui", authorize, {"method": "revoke_models"})
        require(
            armed["model_ready"] == "mcp"
            and armed["model_policy"] == "adaptive"
            and revoked["model_ready"] is None
            and revoked["model_policy"] is None,
            "Authorize and revoke a model task",
        )
        execute("reflexlab-host", "invalid", code=2)
        execute("reflexlab-regular-host", "invalid", code=2)

        def rpc(i, method, **params):
            return {"jsonrpc": "2.0", "id": i, "method": method, "params": params}

        init, tools, status, denied, unarmed = ask(
            "mcp",
            rpc(1, "initialize", protocolVersion="2025-06-18"),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            rpc(2, "tools/list"),
            rpc(3, "tools/call", name="reflexlab_status", arguments={}),
            rpc(4, "tools/call", name="reflexlab_cloud", arguments={}),
            rpc(
                5,
                "tools/call",
                name="reflexlab_shop",
                arguments={"goal": "Search Apple for iPhone", "models": "live"},
            ),
        )
        require(init["result"]["serverInfo"]["version"] == VERSION, "MCP version")
        names = sorted(item["name"] for item in tools["result"]["tools"])
        require(
            names
            == [
                "reflexlab_" + action
                for action in ("drag", "pause", "resume", "shop", "status", "stop")
            ],
            "MCP tool list",
        )
        require(
            json.loads(status["result"]["content"][0]["text"])["phase"] == "idle",
            "MCP status",
        )
        require(denied["error"]["code"] == -32602, "No cloud tool")
        opt_in = sorted(
            item["name"]
            for item in tools["result"]["tools"]
            if item["inputSchema"]["properties"].get("models", {}).get("enum")
            == ["live"]
        )
        require(opt_in == ["reflexlab_drag", "reflexlab_shop"], "Model opt-in")
        require(
            unarmed["result"]["isError"]
            and "Authorize" in unarmed["result"]["content"][0]["text"],
            "MCP requires local authorization",
        )
        report.update(
            tools=names,
            unconfigured_browser_blocked=True,
            cloud_tool_absent=True,
            model_opt_in=opt_in,
            revoked_task_blocked=True,
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.app.resolve()), indent=2))
