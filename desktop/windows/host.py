"""Share the Desktop state machine with Chrome and local stdio clients."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat

from reflexlab.desktop import Desktop, EXTENSION, HOST, host_lock
from reflexlab.desktop_bridge import TOOLS
from reflexlab.models import Stopped

ORIGIN = f"chrome-extension://{EXTENSION}/"
REGISTRY = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST}"
BRIDGE = "ReflexLabBridge.exe"
WINDOWS_INSTRUCTIONS = (
    "For a requested Apple US or Sanmin search, use ReflexLab MCP directly. "
    "Check reflexlab_status first. If disconnected or busy, stop and explain. "
    "Pass the original goal to reflexlab_shop once. Omit models for local execution. "
    "Poll reflexlab_status with the returned id as task_id. Verify the requested steps. "
    "If a tool fails, report the failure. Do not switch to Computer Use, input simulation, "
    "external browser automation or a separate stdio client."
)

# Use an allowlist so a new Mac tool does not silently become a Windows capability.
WINDOWS_TOOLS = [
    spec
    | {
        "description": "Start a read-only Apple US or Sanmin search in Chrome. "
        "Pass the original English, Chinese, Japanese or Spanish shopping instruction. "
        "For example, Search Apple for iPhone, filter Accessories and open the first result. "
        "Use this tool directly for supported requests. Check reflexlab_status first. "
        "If Chrome is disconnected or a task fails, report the problem and stop. "
        "Do not fall back to Computer Use. Poll reflexlab_status with the returned id."
    }
    if spec["name"] == "reflexlab_shop"
    else spec
    for spec in TOOLS
    if spec["name"]
    in {
        "reflexlab_shop",
        "reflexlab_status",
        "reflexlab_pause",
        "reflexlab_resume",
        "reflexlab_stop",
    }
]


def desktop(root=None):
    def disconnected():
        raise Stopped("Connect the ReflexLab extension in Chrome first.")

    if root is None:
        local = Path(os.environ.get("LOCALAPPDATA", ""))
        if not local.is_absolute():
            raise Stopped("Windows local app data is unavailable.")
        root = local / "ReflexLab"
    return Desktop(root, launch=disconnected)


def mcp_command(folder):
    path = str(folder / BRIDGE).replace("'", "''")
    return f"codex mcp add reflexlab-windows -- '{path}' --mcp"


def descriptor(folder):
    return dict(
        name=HOST,
        description="ReflexLab Desktop for Windows",
        type="stdio",
        path=str(folder / BRIDGE),
        allowed_origins=[ORIGIN],
    )


def _linked(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def registered(engine, folder, registry=None):
    """Check the manifest and HKCU without opening the host lock for writing."""
    if registry is None:
        import winreg as registry

    path = engine.root / (HOST + ".json")
    if _linked(engine.root) or _linked(path):
        raise Stopped("Invalid host location.")
    if path.exists() and json.loads(path.read_text(encoding="utf-8")) != descriptor(
        folder
    ):
        raise Stopped("Another host manifest is present.")
    try:
        key = registry.OpenKey(registry.HKEY_CURRENT_USER, REGISTRY)
    except FileNotFoundError:
        return False
    with key:
        if (
            not path.exists()
            or registry.QueryInfoKey(key)[:2] != (0, 1)
            or registry.QueryValueEx(key, "") != (str(path), registry.REG_SZ)
        ):
            raise Stopped("Another Chrome host is registered.")
    return True


def register(engine, folder, *, remove=False, registry=None):
    """Change only our own per-user entry. Do not take over another installation."""
    if registry is None:
        import winreg as registry

    root = engine.root
    path = root / (HOST + ".json")
    expected = descriptor(folder)
    if not (folder.is_absolute() and path.is_absolute()) or any(
        _linked(p) for p in (root, path, folder, folder / BRIDGE)
    ):
        raise Stopped("Invalid installation path.")
    if not remove and not (folder / BRIDGE).is_file():
        raise Stopped("Extract the complete archive first.")

    with host_lock(root):
        user = registry.HKEY_CURRENT_USER
        exists = registered(engine, folder, registry)
        if remove:
            if exists:
                registry.DeleteKey(user, REGISTRY)
            path.unlink(missing_ok=True)
            return
        if exists:
            return
        created = False
        try:
            if not path.exists():
                with path.open("x", encoding="utf-8") as stream:
                    created = True
                    json.dump(expected, stream)
            with registry.CreateKey(user, REGISTRY) as key:
                if registry.QueryInfoKey(key)[:2] != (0, 0):
                    raise Stopped("Another Chrome host is registered.")
                registry.SetValueEx(key, "", 0, registry.REG_SZ, str(path))
        except Exception:
            if created:
                path.unlink(missing_ok=True)
            raise
