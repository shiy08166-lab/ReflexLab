"""Local-only transports for ReflexLab Desktop. No TCP server, scripts or caller-supplied URLs."""

from __future__ import annotations

import asyncio
from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import secrets
import select
import struct
import subprocess
import sys

from .desktop import Desktop, EXTENSION, HOME, child_environment, host_lock
from .models import Stopped

LIMIT = 65536
VERSION = "0.3.0-alpha.2"


def start_browser(browser, extension, profile):
    if not browser:
        raise Stopped("Open Chrome with the ReflexLab extension enabled.")
    if not Path(browser).is_file() or not (extension / "manifest.json").is_file():
        raise Stopped("Reinstall the desktop browser adapter.")
    try:
        _spawn_browser(browser, extension, profile)
    except OSError:
        raise Stopped("Unable to open Chrome. Check the configured browser.") from None


def _spawn_browser(browser, extension, profile):
    subprocess.Popen(
        [
            browser,
            "--user-data-dir=" + str(profile),
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-sync",
            "--load-extension=" + str(extension),
            "about:blank",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        env=child_environment(),
    )


def _read_bytes(stream, size):
    data = bytearray()
    while len(data) < size:
        chunk = stream.read(size - len(data))
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def read_native(stream):
    head = _read_bytes(stream, 4)
    if not head:
        return None
    if len(head) != 4:
        raise ValueError("truncated frame")
    size = struct.unpack("=I", head)[0]
    if not 0 < size <= LIMIT:
        raise ValueError("invalid message size")
    data = _read_bytes(stream, size)
    if len(data) != size:
        raise ValueError("incomplete message")
    message = json.loads(data)
    if not isinstance(message, dict):
        raise ValueError("not an object")
    return message


def _windows_events(stream):
    """Windows select() does not support Chrome's native messaging pipes."""
    import ctypes
    from ctypes import wintypes
    import msvcrt
    import time

    handle = msvcrt.get_osfhandle(stream.fileno())
    peek = ctypes.WinDLL("kernel32", use_last_error=True).PeekNamedPipe
    peek.restype = wintypes.BOOL
    peek.argtypes = (
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.LPDWORD,
        wintypes.LPDWORD,
        wintypes.LPDWORD,
    )

    def readable(timeout):
        available = wintypes.DWORD()
        end = time.monotonic() + min(timeout, 0.05)
        while True:
            if not peek(handle, None, 0, None, ctypes.byref(available), None):
                # Let the reader consume EOF on a disconnected browser.
                return True
            if available.value:
                return True
            remaining = end - time.monotonic()
            if remaining <= 0:
                return False
            time.sleep(min(remaining, 0.008))

    return readable


@contextmanager
def _host_events(root, stream):
    """Wake on task publication or a Chrome receipt, with the old timed fallback."""
    if os.name == "nt":
        yield _windows_events(stream)
        return
    with ExitStack() as stack:
        queue = None
        if hasattr(select, "kqueue"):
            try:
                fd = os.open(root, getattr(os, "O_EVTONLY", os.O_RDONLY))
                stack.callback(os.close, fd)
                queue = select.kqueue()
                stack.callback(queue.close)
                changes = [
                    select.kevent(
                        stream.fileno(),
                        filter=select.KQ_FILTER_READ,
                        flags=select.KQ_EV_ADD,
                    ),
                    # The task file is atomically replaced. Watch its parent.
                    select.kevent(
                        fd,
                        filter=select.KQ_FILTER_VNODE,
                        flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                        fflags=select.KQ_NOTE_WRITE,
                    ),
                ]
                queue.control(changes, 0, 0)
            except (OSError, ValueError):
                queue = None

        def readable(timeout):
            nonlocal queue
            if queue is not None:
                try:
                    events = queue.control(None, 2, timeout)
                    return any(e.filter == select.KQ_FILTER_READ for e in events)
                except OSError:
                    queue = None
            return bool(select.select([stream], [], [], timeout)[0])

        yield readable


def native(engine, origin):
    if origin != "chrome-extension://" + EXTENSION + "/":
        return 2
    session = secrets.token_hex(8)
    stream = sys.stdin.buffer
    if os.name == "nt":
        import msvcrt

        for pipe in (sys.stdin, sys.stdout):
            msvcrt.setmode(pipe.fileno(), os.O_BINARY)
        # PeekNamedPipe cannot see bytes read ahead by a BufferedReader.
        stream = getattr(stream, "raw", stream)
    with (
        host_lock(engine.root),
        _host_events(engine.root, stream) as readable,
    ):
        last = None
        receipt = None
        while True:
            command = engine.exchange(session, receipt)
            if not (
                command.get("phase") == "paused"
                and receipt
                and (command["id"], command["index"])
                == (receipt.get("id"), receipt.get("index"))
            ):
                receipt = None
            if command != last:
                data = json.dumps(command).encode()
                sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)
                sys.stdout.buffer.flush()
                last = command
            interval = 0.08 if command["phase"] != "idle" else 0.35
            if readable(interval):
                receipt = read_native(stream)
                if receipt is None:
                    return 0


def tool(name, description, params, required):
    return {
        "name": "reflexlab_" + name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": params,
            "required": required,
            "additionalProperties": False,
        },
    }


LIVE_MODE = {
    "models": {
        "type": "string",
        "enum": ["live"],
        "description": "Optional. Use the next grant authorized for MCP in the app. The user chooses every-step or on-demand decisions there. Omit for local execution. Never pass credentials.",
    }
}
ID = {"task_id": {"type": "string", "pattern": "^[0-9a-f]{16}$"}}
TOOLS = [
    tool(
        "drag",
        "Drag one to three prepared .txt samples from Finder into the prepared RL-List in TextEdit. "
        "Requires local preparation by the user. Pass the original instruction, for example "
        "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit. "
        "Poll reflexlab_status until the task ends. Never resume a takeover without user approval.",
        {**LIVE_MODE, "goal": {"type": "string", "minLength": 1, "maxLength": 240}},
        ["goal"],
    ),
    tool(
        "shop",
        "Start one visible, read-only task on request. Pass the original natural language goal. "
        "Apple US and Sanmin support numbered results. On a catalog-enabled Mac, Arduino, Adafruit and Project Gutenberg support named results. "
        'For example, On Arduino, search for "uno", filter by "Board" and open "Arduino Uno Rev3". '
        "Returns a task ID. Poll reflexlab_status for completion.",
        {**LIVE_MODE, "goal": {"type": "string", "minLength": 1, "maxLength": 240}},
        ["goal"],
    ),
    tool(
        "status",
        "Read a task by ID, or inspect current desktop activity. Check phase and verified steps.",
        ID,
        [],
    ),
    tool(
        "pause",
        "Pause an active task before the next action. An in-flight load may finish.",
        ID,
        ["task_id"],
    ),
    tool("resume", "Resume a paused task.", ID, ["task_id"]),
    tool(
        "stop",
        "Cancel remaining steps and leave the current shopping tab open.",
        ID,
        ["task_id"],
    ),
]


def rpc(engine, msg, show=None, *, tools=TOOLS, instructions=None):
    """MCP can request a pre-authorized task. It cannot configure providers or keys."""
    if (
        not isinstance(msg, dict)
        or msg.get("jsonrpc") != "2.0"
        or not isinstance(msg.get("method"), str)
    ):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid request"},
        }
    if "id" not in msg:
        return None
    response = {"jsonrpc": "2.0", "id": msg["id"]}
    method = msg["method"]
    params = msg.get("params", {})
    if not isinstance(params, dict):
        return response | {"error": {"code": -32602, "message": "Invalid params"}}
    if method == "initialize":
        version = params.get("protocolVersion")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2025-11-25"
        result = {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "reflexlab", "version": VERSION},
        }
        if instructions:
            result["instructions"] = instructions
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tools}
    elif method == "tools/call":
        spec = next((t for t in tools if t["name"] == params.get("name")), None)
        args = params.get("arguments", {})
        if (
            not spec
            or not isinstance(args, dict)
            or not set(spec["inputSchema"]["required"]) <= set(args)
            or not set(args) <= set(spec["inputSchema"]["properties"])
            or not all(isinstance(v, str) for v in args.values())
            or ("models" in args and args["models"] != "live")
        ):
            return response | {
                "error": {
                    "code": -32602,
                    "message": "Unknown tool or invalid arguments",
                }
            }
        op = spec["name"].removeprefix("reflexlab_")
        try:
            state = engine.request("run" if op == "shop" else op, source="mcp", **args)
            # A floating panel could intercept the first native click.
            if op == "shop" and show and not state.get("pointer_speed"):
                show()
            text = json.dumps(state, ensure_ascii=False)
            failed = False
        except Stopped as e:
            text = str(e)
            failed = True
        result = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        return response | {"error": {"code": -32601, "message": "Method not found"}}
    return response | {"result": result}


def serve(
    engine,
    mcp=False,
    show=None,
    refresh=None,
    *,
    allow_models=False,
    tools=TOOLS,
    instructions=None,
):
    for raw in sys.stdin.buffer:
        if len(raw) > LIMIT:
            return 2
        try:
            msg = json.loads(raw)
            if refresh:
                refresh()
            if mcp:
                out = rpc(engine, msg, show, tools=tools, instructions=instructions)
            elif allow_models and msg.get("method") in ("arm_models", "revoke_models"):
                from .live_models import configure

                try:
                    out = configure(engine, msg)
                finally:
                    msg.clear()
                    raw = b""
            else:
                out = engine.request(
                    msg.get("method"),
                    goal=msg.get("goal"),
                    task_id=msg.get("task_id"),
                    pointer_speed=msg.get("pointer_speed"),
                    models=msg.get("models"),
                )
        except Stopped as e:
            out = {"rejected": str(e)}
        except (ValueError, TypeError, AttributeError):
            out = (
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Parse error"},
                }
                if mcp
                else {"rejected": "Invalid request"}
            )
        if out is not None:
            print(json.dumps(out, ensure_ascii=False), flush=True)
    return 0


def main(resources, mode, args, *, root=HOME):
    os.umask(0o077)
    config = json.loads((resources / "settings.json").read_text())
    trial = config.get("trial", False)
    if trial:
        from .trial_setup import SUPPORT, browser_settings, setup

        if root == HOME:
            root = Path.home() / SUPPORT
        if mode == "setup":
            return setup(resources, root)
        config = browser_settings(resources, root)
    profile = root / "Browser"

    def start_catalog(task_id):
        try:
            subprocess.Popen(
                [str(resources / "reflexlab-catalog"), "--task", task_id],
                cwd=resources,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                env=child_environment(),
            )
        except OSError:
            raise Stopped("Unable to open the dedicated catalog browser.") from None

    def launch():
        if trial and not config["configured"]:
            raise Stopped("Choose a browser in Trial setup first.")
        start_browser(config["browser"], resources / "extension", profile)

    def refresh():
        config.update(browser_settings(resources, root))
        engine.launch_catalog = start_catalog if config["catalog"] else None

    enabled = config.get("catalog") and config["browser"]
    engine = Desktop(
        root=root,
        launch=launch,
        launch_catalog=start_catalog if enabled else None,
    )
    if mode == "catalog" and (enabled or trial and args[:1] == ["--prepare-drag"]):
        if args[:1] == ["--prepare-drag"]:
            from .mac_drag import prepare

            return asyncio.run(prepare(engine, args[1:]))
        from .desktop_catalog import session

        return asyncio.run(session(engine, resources, config["browser"], args))
    if mode == "host" or (trial and mode == "regular-host"):
        if trial and (
            not config["configured"]
            or (mode == "regular-host") != (config["browser"] is None)
        ):
            return 2
        return native(engine, args[0] if args else "")
    if mode == "ui":
        return serve(engine, refresh=refresh if trial else None, allow_models=trial)
    if mode == "mcp":

        def show():
            try:
                subprocess.Popen(
                    ["/usr/bin/open", "-g", str(resources.parent.parent)],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=child_environment(),
                )
            except OSError:
                pass

        return serve(engine, True, show, refresh=refresh if trial else None)
    return 2
