"""Offline coverage for the desktop application, host and agent contract."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from reflexlab.models import Stopped
from reflexlab.shopping import parse_goal, product_url, search_url, verified_step

if sys.platform != "win32":
    from reflexlab.desktop import Desktop, EXTENSION, host_lock
    from reflexlab.desktop_bridge import LIMIT, _host_events, native, read_native, rpc

APPLE = "在苹果官网搜索 iPhone，筛选配件，打开第一项"
BOOK = "Search Sanmin for Python, filter Traditional Chinese books and open the second result"
SEARCH = {
    "url": "https://www.sanmin.com.tw/search?k=Python",
    "categories": ["外文書", "繁體書"],
}
FILTER = {
    "url": SEARCH["url"] + "&pt=t",
    "selected": "繁體書",
    "products": [
        {"title": "Title A", "url": "https://www.sanmin.com.tw/product/index/123"},
        {"title": "Title B", "url": "https://www.sanmin.com.tw/product/index/456"},
    ],
}
DETAIL = FILTER["products"][1]


class WorkerTests(unittest.TestCase):
    @unittest.skipUnless(
        shutil.which("node"), "Install Node.js 20+ to test the Chrome worker"
    )
    def test_worker(self):
        target = Path(__file__).with_name("desktop_extension.cjs")
        run = subprocess.run(
            ["node", "--test", str(target)], capture_output=True, text=True, timeout=15
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


class Plans(unittest.TestCase):
    def test_bilingual(self):
        self.assertEqual(
            parse_goal(APPLE),
            parse_goal(
                "Search Apple for iPhone, filter Accessories and open the first result"
            ),
        )
        self.assertEqual(
            parse_goal(BOOK),
            parse_goal("在三民书局搜索 Python，筛选繁体书，打开第 2 本"),
        )
        for plan in (
            parse_goal(BOOK),
            parse_goal(
                "Find Python on Sanmin, filter Traditional Chinese books and open the second result"
            ),
        ):
            self.assertEqual(
                plan,
                dict(
                    site="sanmin",
                    query="Python",
                    category="繁體書",
                    count=3,
                    position=2,
                ),
            )
        self.assertEqual(
            parse_goal("在三民書局搜尋 Linux，篩選簡體書，打開第十本")["position"], 10
        )
        self.assertEqual(
            parse_goal("Search Apple for iPad, filter Accessories and open second.")[
                "position"
            ],
            2,
        )

    def test_model_numbers_do_not_open_details(self):
        p = parse_goal("Search Apple for iPhone 16")
        self.assertEqual((p["query"], p["count"]), ("iPhone 16", 1))
        self.assertEqual(
            parse_goal("在三民书局搜索 Python 第2版")["query"], "Python 第2版"
        )
        self.assertEqual(
            parse_goal("Search Apple iPad, filter Accessories, open the third")[
                "position"
            ],
            3,
        )
        self.assertEqual(
            parse_goal("在三民书局搜索 C++，筛选繁体书，打开第4本")["position"], 4
        )

    def test_short_tasks(self):
        self.assertEqual(parse_goal("Search Apple for MacBook Air")["count"], 1)
        self.assertEqual(parse_goal("在三民书局查找 Excel 只看外文书")["count"], 2)
        self.assertEqual(
            search_url(parse_goal('Find "Apple Watch" on Apple')),
            "https://www.apple.com/us/search/Apple%20Watch",
        )
        self.assertEqual(
            search_url(parse_goal("在三民书局找 C++")),
            "https://www.sanmin.com.tw/search?k=C%2B%2B",
        )

    def test_unsupported(self):
        for goal in (
            "",
            "Search Apple for iPhone and buy one",
            "Find books on nowhere",
            "Search Amazon for iPhone cases",
            "搜索 iPhone，付款",
            "在三民书局查找 Python 打开第十一本",
            "Search Apple for iPad, filter by price",
            "Search Apple for iPhone on Sanmin",
            "Search Apple for iPhone and open the 12th result",
            "Search Apple for iPhone and filter by color",
            "Search Apple for iPhone https://example.org",
            APPLE * 20,
        ):
            with self.subTest(goal=goal[:32]), self.assertRaises(Stopped):
                parse_goal(goal)

    def test_canonical_link(self):
        link = "https://www.apple.com/shop/product/abc/a/case"
        self.assertEqual(product_url("apple-us", link + "?fnode=discard#anchor"), link)
        for invalid in (
            "http://www.apple.com/shop/product/test",
            "https://www.apple.com/cart",
            "https://www.apple.com.example.org/shop/product/x",
            "https://www.apple.com/shop/product/item/%2e%2e/other",
        ):
            with self.assertRaises(Stopped):
                product_url("apple-us", invalid)

    def test_wrong_receipts(self):
        plan = parse_goal(BOOK)
        for i, ob in (
            (0, SEARCH | {"categories": ["外文書"]}),
            (0, SEARCH | {"url": SEARCH["url"] + "x"}),
            (1, FILTER | {"selected": "外文書"}),
            (1, FILTER | {"url": SEARCH["url"] + "&pt=a"}),
            (1, FILTER | {"products": [DETAIL]}),
            (2, DETAIL | {"title": "Other title"}),
            (2, DETAIL | {"url": FILTER["products"][0]["url"]}),
        ):
            with self.subTest(i=i), self.assertRaises(Stopped):
                verified_step(
                    plan, i, ob, [{}, dict(title=DETAIL["title"], target=DETAIL["url"])]
                )


@unittest.skipIf(sys.platform == "win32", "Uses a POSIX native host")
class Adapter(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.launch = Mock()
        self.engine = Desktop(self.root, self.launch)
        self.session = host_lock(self.root)
        self.addCleanup(self.session.close)

    def start(self, goal=BOOK):
        s = self.engine.request("run", goal=goal)
        self.tid = s["id"]
        return self.engine.exchange("host")

    def observe(self, index, observation):
        return self.engine.exchange(
            "host", dict(id=self.tid, index=index, observation=observation)
        )

    def control(self, method):
        return self.engine.request(method, task_id=self.tid)

    def test_complete_and_retrieve(self):
        self.assertEqual(self.start()["index"], 0)
        filter_command = self.observe(0, SEARCH)
        self.assertEqual(filter_command["code"], "t")
        self.assertFalse(filter_command["preload"])
        self.assertEqual(self.observe(1, FILTER)["target"], DETAIL["url"])
        self.assertEqual(self.observe(2, DETAIL)["phase"], "idle")
        state = self.control("status")
        self.assertEqual(state["phase"], "done")
        self.assertEqual(
            state["steps"][0]["decision"]["model"], "lexical-ranker-baseline"
        )
        self.assertEqual(state["steps"][2]["label"], "Title B")
        self.assertEqual(state["latency"]["n"], 3)
        self.assertNotIn("owner", state)
        self.assertTrue((self.root / "runs" / (self.tid + ".json")).is_file())
        self.engine.request("run", goal=APPLE)
        self.assertEqual(state, self.control("status"))
        self.launch.assert_not_called()

    def test_owner_disconnect(self):
        self.start()
        self.session.close()
        self.assertEqual(self.control("status")["phase"], "failed")
        self.engine.request("run", goal=APPLE)
        self.launch.assert_called_once()

    def test_pause_resume_and_late_stop(self):
        self.start()
        self.control("pause")
        self.assertEqual(self.observe(0, SEARCH)["phase"], "paused")
        self.assertEqual(self.control("status")["steps"], [])
        self.control("resume")
        self.assertEqual(self.observe(0, SEARCH)["index"], 1)
        self.assertEqual(self.observe(0, SEARCH)["index"], 1)
        self.control("stop")
        self.assertEqual(self.observe(1, FILTER)["phase"], "idle")
        self.assertEqual(self.control("status")["phase"], "stopped")
        self.assertEqual(len(self.control("status")["steps"]), 1)

    def test_conflicts_and_wrong_id(self):
        self.start()
        with self.assertRaises(Stopped):
            self.engine.request("run", goal=APPLE)
        with self.assertRaises(Stopped):
            self.engine.request("stop", task_id="not-the-task")
        self.control("stop")
        new = self.engine.request("run", goal=APPLE)
        current = self.observe(0, SEARCH)
        self.assertEqual((current["id"], current["index"]), (new["id"], 0))

    def test_timeout_and_host_restart(self):
        self.start()
        self.assertEqual(self.engine.exchange("other")["phase"], "idle")
        self.assertEqual(self.control("status")["phase"], "failed")
        self.start()
        with patch("reflexlab.desktop.now", return_value=1e14):
            self.assertEqual(self.control("status")["phase"], "failed")

    def test_missing_extension_fails_early(self):
        self.session.close()
        task = self.engine.request("run", goal=BOOK)
        self.launch.assert_called_once_with()
        record = json.loads(self.engine.path.read_text())
        with patch("reflexlab.desktop.now", return_value=record["stage_begin"] + 16000):
            result = self.engine.request("status", task_id=task["id"])
        self.assertEqual(result["phase"], "failed")
        self.assertIn("Extension did not connect", result["error"])

    def test_diagnostics_are_numeric_and_scoped(self):
        self.start()
        self.engine.exchange(
            "host",
            dict(
                id=self.tid,
                index=0,
                observation=SEARCH,
                timing={
                    "format": 1,
                    "checks": 3,
                    "html": "omit",
                    "dom_checks": 4,
                    "preload_target": "omit",
                    "mutation_batches": 2,
                    "preload_requested": True,
                    "dom_wait_ms": 26.9876,
                    "page_age_ms": -1,
                    "location_ms": 1.23456,
                    "interactive_ms": "no",
                },
            ),
        )
        step = self.control("status")["steps"][0]
        self.assertEqual(
            step["timing"],
            {
                "format": 1,
                "checks": 3,
                "location_ms": 1.235,
                "dom_checks": 4,
                "mutation_batches": 2,
                "dom_wait_ms": 26.988,
            },
        )
        self.engine.exchange(
            "host", dict(id=self.tid, index=1, error="timeout", timing={"checks": 9})
        )
        log = json.loads((self.root / "runs" / (self.tid + ".json")).read_text())
        self.assertEqual(log["failed_step"]["action"], "filter")
        self.assertEqual(log["failed_step"]["timing"], {"checks": 9})
        self.assertEqual(log["phase"], "failed")

    def test_mismatched_dom(self):
        self.start()
        self.assertEqual(self.observe(0, SEARCH | {"categories": []})["phase"], "idle")
        self.assertEqual(self.control("status")["phase"], "failed")

    def test_host_wakeup_never_reads_a_directory_event_as_a_receipt(self):
        reader, writer = os.pipe()
        with os.fdopen(reader, "rb") as source, os.fdopen(writer, "wb") as sink:
            with _host_events(self.root, source) as readable:
                (self.root / "task-update").touch()
                self.assertFalse(readable(0.01))
                sink.write(b"r")
                sink.flush()
                self.assertTrue(readable(1))
                self.assertEqual(source.read(1), b"r")
            with patch("select.kqueue", create=True, side_effect=OSError):
                with _host_events(self.root, source) as fallback:
                    self.assertFalse(fallback(0))
                    sink.close()
                    self.assertTrue(fallback(1))
                    self.assertEqual(source.read(1), b"")

    def test_extension_identity_and_frames(self):
        path = Path(__file__).parents[1] / "desktop/extension/manifest.json"
        manifest = json.loads(path.read_text())
        key = base64.b64decode(manifest["key"])
        encoded = hashlib.sha256(key).hexdigest()[:32]
        self.assertEqual("".join(chr(97 + int(c, 16)) for c in encoded), EXTENSION)
        self.assertEqual(set(manifest["permissions"]), {"scripting", "nativeMessaging"})
        self.assertEqual(
            set(manifest["host_permissions"]),
            {"https://www.apple.com/*", "https://www.sanmin.com.tw/*"},
        )
        self.assertEqual(native(self.engine, "chrome-extension://unknown/"), 2)
        frame = json.dumps({"message": "test"}).encode()
        self.assertEqual(
            read_native(io.BytesIO(struct.pack("=I", len(frame)) + frame)),
            {"message": "test"},
        )
        for packet in [
            b"bad",
            struct.pack("=I", LIMIT + 1),
            struct.pack("=I", 9) + b"{}",
        ]:
            with self.assertRaises(ValueError):
                read_native(io.BytesIO(packet))

    def test_mcp(self):
        def call(method, **params):
            return rpc(
                self.engine, dict(jsonrpc="2.0", id=3, method=method, params=params)
            )

        self.assertIn(
            "tools",
            call("initialize", protocolVersion="2025-06-18")["result"]["capabilities"],
        )
        self.assertIsNone(
            rpc(self.engine, dict(jsonrpc="2.0", method="notifications/initialized"))
        )
        self.assertEqual(len(call("tools/list")["result"]["tools"]), 6)
        self.assertIn(
            "error",
            call(
                "tools/call",
                name="reflexlab_shop",
                arguments={"goal": BOOK, "url": "other"},
            ),
        )

        def tool(name, **args):
            r = call("tools/call", name="reflexlab_" + name, arguments=args)["result"]
            self.assertFalse(r["isError"])
            return json.loads(r["content"][0]["text"])

        task = tool("shop", goal=APPLE)
        self.assertEqual(task["source"], "mcp")
        for method, phase in [
            ("pause", "paused"),
            ("status", "paused"),
            ("resume", "running"),
            ("stop", "stopped"),
        ]:
            self.assertEqual(tool(method, task_id=task["id"])["phase"], phase)
        self.assertTrue(
            call("tools/call", name="reflexlab_shop", arguments={"goal": "purchase"})[
                "result"
            ]["isError"]
        )
