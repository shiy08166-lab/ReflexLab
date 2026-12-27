"""Exercise the configured MCP server via an ephemeral Codex app-server session. No model turns."""

from pathlib import Path
import os
import subprocess
import shutil
import json
import time
import selectors


class CodexSculta:
    def __init__(self, root: Path):
        self.serial = 0
        self.remain = b""
        self.p = subprocess.Popen(
            [shutil.which("codex"), "app-server", "--listen", "stdio://"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
            cwd=root,
        )
        try:
            self.request(
                "initialize",
                {
                    "clientInfo": {
                        "name": "reflexlab_sculta",
                        "title": "ReflexLab Sculta",
                        "version": "0.3.0",
                    },
                    "capabilities": {"experimentalApi": True},
                },
            )
            self.send({"method": "initialized"})
            self.thread = self.request(
                "thread/start", {"ephemeral": True, "cwd": str(root)}
            )["thread"]["id"]
            for _ in range(25):
                status = self.request(
                    "mcpServerStatus/list",
                    {
                        "serverName": "sculta",
                        "threadId": self.thread,
                        "detail": "toolsAndAuthOnly",
                    },
                )
                rows = [r for r in status["data"] if r.get("name") == "sculta"]
                if rows and rows[0].get("tools"):
                    break
                time.sleep(0.3)
            if not rows:
                raise RuntimeError("Register the Sculta MCP server first.")
            self.tools = sorted(rows[0]["tools"])
            if "eval" not in self.tools:
                raise RuntimeError("Sculta eval unavailable.")
        except BaseException:
            self.close()
            raise

    def send(self, d):
        self.p.stdin.write((json.dumps(d, ensure_ascii=False) + "\n").encode())
        self.p.stdin.flush()

    def request(self, method, params):
        self.serial += 1
        self.send(dict(method=method, id=self.serial, params=params))
        limit = time.monotonic() + 45
        while time.monotonic() < limit:
            while b"\n" not in self.remain:
                with selectors.DefaultSelector() as sel:
                    sel.register(self.p.stdout, selectors.EVENT_READ)
                    if not sel.select(max(0.01, limit - time.monotonic())):
                        raise TimeoutError(method)
                raw = os.read(self.p.stdout.fileno(), 65536)
                if not raw:
                    raise RuntimeError("Codex app-server exited")
                self.remain += raw
            line, self.remain = self.remain.split(b"\n", 1)
            msg = json.loads(line)
            if "method" in msg and "id" in msg:
                raise RuntimeError("Unexpected app-server request " + msg["method"])
            if msg.get("id") != self.serial:
                continue
            if "error" in msg:
                raise RuntimeError(method + " " + str(msg["error"].get("code")))
            return msg["result"]
        raise TimeoutError(method)

    def call(self, name, params):
        if name != "eval":
            raise ValueError("Only modeling requests are supported.")
        return self.request(
            "mcpServer/tool/call",
            {
                "server": "sculta",
                "threadId": self.thread,
                "tool": name,
                "arguments": params,
            },
        )

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            self.p.terminate()
            self.p.wait(timeout=8)
