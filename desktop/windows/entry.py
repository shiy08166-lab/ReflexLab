"""The window and bridge share a distribution, but never each other's input."""

import os
from pathlib import Path
import sys

from desktop.windows.host import (
    BRIDGE,
    ORIGIN,
    WINDOWS_TOOLS,
    WINDOWS_INSTRUCTIONS,
    desktop,
)
from reflexlab.desktop_bridge import native, serve
from reflexlab.models import Stopped


def main(args):
    frozen = getattr(sys, "frozen", False)
    exe = Path(sys.executable)
    bridge = not frozen or exe.name.casefold() == BRIDGE.casefold()
    if bridge and args == ["--mcp"]:
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
        return serve(
            desktop(), mcp=True, tools=WINDOWS_TOOLS, instructions=WINDOWS_INSTRUCTIONS
        )
    if bridge and args and args[0] == ORIGIN:
        if len(args) > 2 or (
            len(args) == 2 and not args[1].startswith("--parent-window=")
        ):
            return 2
        return native(desktop(), args[0])
    if not args and (not bridge or not frozen) and os.name == "nt":
        from desktop.windows.ui import run

        folder = exe.parent if frozen else Path(__file__).resolve().parents[1]
        run(desktop(), folder)
        return 0
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (OSError, ValueError, Stopped):
        # No stack traces or local paths in Chrome/MCP transports.
        raise SystemExit(1) from None
