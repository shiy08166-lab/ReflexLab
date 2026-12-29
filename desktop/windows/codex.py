"""Explicit per-user Codex setup and a read-only probe of our bundled stdio server."""

import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import tomllib

from desktop.windows.host import (
    BRIDGE,
    WINDOWS_TOOLS,
    WINDOWS_INSTRUCTIONS,
    _linked,
    registered,
)
from reflexlab.desktop import host_lock
from reflexlab.models import Stopped

SERVER = "reflexlab-windows"
CHECKLIST = "Windows-Check.html"


def config_file():
    override = os.environ.get("CODEX_HOME")
    root = Path(override) if override else Path.home() / ".codex"
    if not root.is_absolute() or ".." in root.parts:
        raise ValueError("Invalid Codex home.")
    return root / "config.toml"


def _read(path):
    if _linked(path.parent) or _linked(path):
        raise ValueError("Linked configuration.")
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Unsupported configuration file.")
    return path.read_bytes()


def _save(path, original, updated):
    # Keep the original in place until a complete, validated replacement is ready.
    path.parent.mkdir(mode=0o700, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temp = Path(handle.name)
    try:
        with handle:
            handle.write(updated)
        if _read(path) != original:
            raise ValueError("Configuration changed while editing.")
        if original is None:
            # Exclusive creation. Never replace a file that appeared in the meantime.
            if os.name == "nt":
                os.rename(temp, path)  # Windows never replaces an existing file here.
            else:
                os.link(temp, path)
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _block(command, newline):
    quoted = json.dumps(command, ensure_ascii=False)
    return newline.join(
        [
            b"",
            b"# ReflexLab Windows MCP",
            f"[mcp_servers.{SERVER}]".encode(),
            f"command = {quoted}".encode("utf-8"),
            b'args = ["--mcp"]',
            b'env_vars = ["LOCALAPPDATA"]',
            b"startup_timeout_sec = 20",
            b"",
        ]
    )


def _parse(raw):
    data = tomllib.loads(raw.decode("utf-8"))
    if not isinstance(data.get("mcp_servers", {}), dict):
        raise ValueError("Invalid server table.")
    return data


def configuration(folder, action="check"):
    """Never enable a disabled server, update another installation or print user TOML."""
    path = config_file()
    original = _read(path)
    raw = original or b""
    data = _parse(raw)
    servers = data.get("mcp_servers", {})
    command = str(folder / BRIDGE)
    manual = {"command": command, "args": ["--mcp"]}
    expected = manual | {"env_vars": ["LOCALAPPDATA"], "startup_timeout_sec": 20}
    current = servers.get(SERVER)
    block = _block(command, b"\r\n" if b"\r\n" in raw else b"\n")
    if current is not None:
        if current not in (
            expected,
            expected | {"enabled": True},
            manual,
            manual | {"enabled": True},
        ):
            return "configConflict"
        if action != "remove":
            return "configured"
        # Only undo a block created here. Leave manual entries and edits alone.
        if current != expected or raw.count(block) != 1:
            return "configManual"
        updated = raw.replace(block, b"", 1)
        del servers[SERVER]
        if not servers and "mcp_servers" not in _parse(updated):
            del data["mcp_servers"]
    elif action == "install":
        if not valid_bridge(folder):
            return "bridgeError"
        updated = raw + block
        data.setdefault("mcp_servers", {})[SERVER] = expected
    else:
        return "configMissing"
    if _parse(updated) != data:
        raise ValueError("Unexpected configuration change.")
    _save(path, original, updated)
    if _read(path) != updated:
        raise ValueError("Could not verify configuration.")
    return "configured" if action == "install" else "configRemoved"


def valid_bridge(folder):
    exe = folder / BRIDGE
    return (
        folder.is_absolute()
        and not _linked(folder)
        and not _linked(exe)
        and exe.is_file()
    )


def probe(engine, folder):
    """Talk to the packaged binary only. No shopping action or paid model request."""
    if not valid_bridge(folder):
        raise ValueError("Missing bridge.")
    requests = [
        dict(
            id=1,
            method="initialize",
            params=dict(
                protocolVersion="2025-06-18",
                capabilities={},
                clientInfo=dict(name="reflexlab-check", version="1"),
            ),
        ),
        dict(method="notifications/initialized"),
        dict(id=2, method="tools/list"),
        dict(
            id=3,
            method="tools/call",
            params=dict(name="reflexlab_status", arguments={}),
        ),
    ]
    payload = "".join(json.dumps({"jsonrpc": "2.0", **msg}) + "\n" for msg in requests)
    env = {
        k: os.environ[k]
        for k in (
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "USERPROFILE",
            "APPDATA",
            "PATH",
            "HOME",
        )
        if k in os.environ
    }
    env.update(LOCALAPPDATA=str(engine.root.parent), PYINSTALLER_RESET_ENVIRONMENT="1")
    process = subprocess.run(
        [str(folder / BRIDGE), "--mcp"],
        input=payload.encode(),
        cwd=folder,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        timeout=15,
        check=True,
    )
    replies = [json.loads(line) for line in process.stdout.splitlines()]
    if [m["id"] for m in replies] != [1, 2, 3] or any(
        m.get("jsonrpc") != "2.0" or "error" in m for m in replies
    ):
        raise ValueError("MCP reply mismatch.")
    hello, tools, call = (m["result"] for m in replies)
    if (
        hello["serverInfo"]["name"] != "reflexlab"
        or hello["protocolVersion"] != "2025-06-18"
        or hello.get("instructions") != WINDOWS_INSTRUCTIONS
        or tools["tools"] != WINDOWS_TOOLS
        or call.get("isError")
    ):
        raise ValueError("Unexpected MCP capabilities.")
    state = json.loads(call["content"][0]["text"])
    if (
        state["phase"] not in {"idle", "running", "paused", "done", "failed", "stopped"}
        or type(state["connected"]) is not bool
    ):
        raise ValueError("Invalid status.")
    return state["connected"]


def check(engine, folder, action="check"):
    """Return only localization keys. No config values, task data or error text."""
    connected = None
    try:
        connected = probe(engine, folder)
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
    ):
        pass
    bridge = "toolsReady" if connected is not None else "bridgeError"
    try:
        with host_lock(engine.root, "codex-setup"):
            config = configuration(
                folder, "check" if connected is None and action == "install" else action
            )
    except (ValueError, OSError, RuntimeError):
        config = "configError"
    try:
        if not registered(engine, folder):
            chrome = "registerFirst"
        elif connected is None:
            chrome = "unchecked"
        else:
            chrome = "connected" if connected else "needsExtension"
    except (OSError, ValueError, Stopped, ImportError):
        chrome = "hostError"
    return config, bridge, chrome
