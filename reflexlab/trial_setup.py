"""Local, user-initiated setup for the relocatable trial. No shell evaluation."""

import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile

from .desktop import EXTENSION, HOST, LIVE, Desktop, child_environment, host_lock
from .models import Stopped

NAME = "reflexlab-trial"
BROWSER = "Google Chrome for Testing"
SUPPORT = "Library/Application Support/ReflexLab Trial"


def browser_executable(app):
    root = Path(app)
    if not root.is_absolute() or root.suffix != ".app":
        raise Stopped("Choose Chrome for Testing.")
    info = plistlib.loads((root / "Contents/Info.plist").read_bytes())
    program = root / "Contents/MacOS" / BROWSER
    if (
        info.get("CFBundleIdentifier") != "com.google.chrome.for.testing"
        or info.get("CFBundleExecutable") != BROWSER
        or not program.is_file()
        or not os.access(program, os.X_OK)
    ):
        raise Stopped("Choose Chrome for Testing.")
    return str(program)


def descriptor(resources, regular):
    launcher = "reflexlab-regular-host" if regular else "reflexlab-host"
    return {
        "name": HOST,
        "type": "stdio",
        "path": str(resources / launcher),
        "description": "ReflexLab Trial read-only browser adapter",
        "allowed_origins": ["chrome-extension://" + EXTENSION + "/"],
    }


def save(path, value, *, replace=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        json.dump(value, f)
    try:
        if replace:
            temp.replace(path)
        else:
            os.link(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def host_file(root, regular):
    profile = (
        Path.home() / "Library/Application Support/Google/Chrome"
        if regular
        else root / "Browser"
    )
    return profile / "NativeMessagingHosts" / (HOST + ".json")


def configure_browser(resources, root, request):
    regular = request["method"] == "regular"
    app = None if regular else request["app"]
    if not regular:
        browser_executable(app)
    target = host_file(root, regular)
    desired = descriptor(resources, regular)
    engine = Desktop(root=root)
    if engine.request("status")["phase"] in LIVE:
        return {"result": "browserBusy"}
    # Never redirect an open extension's next command into the other profile.
    try:
        with host_lock(root):
            if target.exists() or target.is_symlink():
                if target.is_symlink() or json.loads(target.read_text()) != desired:
                    return {"result": "hostConflict"}
            else:
                save(target, desired)
            save(root / "browser.json", {"app": app}, replace=True)
    except BlockingIOError:
        return {"result": "browserBusy"}
    return {"result": "regular" if regular else "dedicated"}


def browser_settings(resources, root):
    try:
        app = json.loads((root / "browser.json").read_text())["app"]
        host = host_file(root, app is None)
        if host.is_symlink() or json.loads(host.read_text()) != descriptor(
            resources, app is None
        ):
            raise Stopped("Missing registration")
        browser = None if app is None else browser_executable(app)
        return {"browser": browser, "catalog": bool(browser), "configured": True}
    except (
        Stopped,
        ValueError,
        TypeError,
        KeyError,
        OSError,
        plistlib.InvalidFileException,
    ):
        return {"browser": None, "catalog": False, "configured": False}


def find_codex():
    relative = "Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex"
    for base in (Path("/Applications"), Path.home() / "Applications"):
        for app in ("ChatGPT.app", "Codex.app"):
            for item in (relative, "Contents/Resources/codex"):
                path = base / app / item
                if path.is_file() and os.access(path, os.X_OK):
                    return str(path)
    for base in (
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path.home() / ".local/bin",
    ):
        path = base / "codex"
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def connect_codex(resources):
    cli = find_codex()
    if not cli:
        return {"result": "noCodex"}
    env = child_environment()
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"

    # Only use the explicit local CLI, never a shell or project configuration.
    def run(*args):
        return subprocess.run(
            [cli, "mcp", *args],
            cwd=resources,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            env=env,
            timeout=15,
        )

    prior = run("get", NAME, "--json")
    if prior.returncode == 0:
        return {"result": "registered"}
    if b"No MCP server named 'reflexlab-trial' found" not in prior.stderr:
        return {"result": "setupFailed"}
    added = run("add", NAME, "--", str(resources / "reflexlab-mcp"))
    if added.returncode or run("get", NAME, "--json").returncode:
        return {"result": "setupFailed"}
    return {"result": "codex"}


def handle(resources, root, request):
    method = request.get("method")
    if method == "offline":
        from .trial_demo import local_demo

        return local_demo()
    if method == "cloud":
        from .trial_demo import cloud_demo
        from .trial_models import InvalidModel

        try:
            return cloud_demo(request)
        except InvalidModel as exc:
            return {"result": "badPlanner" if str(exc) == "planner" else "badDecision"}
    if method == "inspect":
        settings = browser_settings(resources, root)
        mode = "dedicated" if settings["browser"] else "regular"
        return {"result": mode if settings["configured"] else "notConfigured"}
    if method in ("regular", "dedicated", "codex"):
        if "/AppTranslocation/" in str(resources) or str(resources).startswith(
            "/Volumes/"
        ):
            return {"result": "moveFirst"}
        if method == "codex":
            return connect_codex(resources)
        return configure_browser(resources, root, request)
    raise Stopped("Unknown action.")


def setup(resources, root):
    # One private request per short-lived process. Never echo provider errors,
    # credentials, model output or paths to the user interface.
    result = {"result": "setupFailed"}
    try:
        request = json.loads(sys.stdin.buffer.readline(8192))
        if request.get("method") == "cloud":
            result = {"result": "cloudFailed"}
        result = handle(resources, root, request)
    except Exception:
        pass
    print(json.dumps(result), flush=True)
    return 0
