"""Offline contracts for the shared catalog worker and both task transports."""

import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, Mock, patch

from reflexlab.catalog_commands import as_goal, catalog_plan
from reflexlab.models import Stopped

if sys.platform != "win32":
    from reflexlab.desktop import Desktop, host_lock
    from reflexlab.desktop_bridge import rpc
    from reflexlab.desktop_catalog import CatalogJob, operate, serve_prepared

BOARD = "在 Arduino 搜索“uno”，筛选“Board”，打开“Arduino Uno Rev3”"
AUTHOR = 'On Project Gutenberg, search for "austen", filter by "Authors" and open "Austen, Jane" with heading "Books by Austen, Jane".'
PART = 'Find keyboard on Adafruit, choose Mechanical Keyboards and open "Switch / plate for 60% keyboards".'


class Commands(unittest.TestCase):
    def test_both_languages_map_to_the_same_named_result(self):
        self.assertEqual(
            catalog_plan(AUTHOR),
            catalog_plan(
                "在古腾堡计划搜索「austen」，选择「Authors」，打开「Austen, Jane」，确认标题为「Books by Austen, Jane」。"
            ),
        )
        self.assertEqual(
            catalog_plan(BOARD),
            catalog_plan(
                "Search Arduino Official Store for uno, filter by Board and open Arduino Uno Rev3."
            ),
        )
        self.assertEqual(
            as_goal(catalog_plan(BOARD)).start, "https://store.arduino.cc/search"
        )
        self.assertEqual(
            catalog_plan(PART)["title"], "Switch / plate for 60% keyboards"
        )

    def test_new_labels_are_taken_from_the_request(self):
        p = catalog_plan("On Adafruit, find tools, select Pliers and view Blue handle")
        self.assertEqual(
            (p["query"], p["category"], p["title"]), ("tools", "Pliers", "Blue handle")
        )
        self.assertEqual(p["title"], p["heading"])
        self.assertIsNone(catalog_plan("Search Apple for iPhone"))
        self.assertIsNone(
            catalog_plan("Find Arduino on Sanmin, filter Traditional Chinese books")
        )
        self.assertIsNone(catalog_plan(None))

    def test_declines_unsupported_actions_and_ambiguous_targets(self):
        for s in (
            BOARD + "，然后购买",
            BOARD + "; send a message",
            BOARD.replace("Board", "登录"),
            BOARD.replace("uno", "https://catalog.example"),
            BOARD.replace("Board", ""),
            'On Adafruit, search for uno on Arduino, filter Board and open "X"',
            "Search Arduino for uno",
            BOARD.replace("uno", "a\nb"),
            BOARD.replace("uno", "person@example.test"),
            'On Arduino, search for "uno", filter by "Board" and open "X" then pay',
        ):
            with self.subTest(s=s), self.assertRaises(Stopped):
                catalog_plan(s)


class Page:
    def __init__(self):
        self.url = as_goal(catalog_plan(BOARD)).start
        self.context = Mock(pages=[self])

    def is_closed(self):
        return False


@unittest.skipIf(sys.platform == "win32", "The desktop engine uses macOS file locks")
class DesktopCatalog(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.launch = Mock()
        self.chrome = Mock()
        self.engine = Desktop(self.root, self.chrome, self.launch)
        self.page = Page()

    def tool(self, name, **arguments):
        reply = rpc(
            self.engine,
            dict(
                jsonrpc="2.0",
                id=2,
                method="tools/call",
                params={"name": "reflexlab_" + name, "arguments": arguments},
            ),
        )["result"]
        self.assertFalse(reply["isError"])
        return json.loads(reply["content"][0]["text"])

    async def test_mcp_shop_and_panel_share_a_single_record(self):
        active = self.tool("shop", goal=BOARD)
        self.assertEqual(active["source"], "mcp")
        self.launch.assert_called_once_with(active["id"])
        self.chrome.assert_not_called()
        self.assertFalse(active["prepared"])
        with self.assertRaises(Stopped):
            self.engine.request("run", goal=PART)
        self.assertEqual(self.engine.exchange("extension"), {"phase": "idle"})
        self.assertEqual(self.engine.request("status")["id"], active["id"])
        with host_lock(self.root, "job-" + active["id"]):
            job = CatalogJob(self.engine, active["id"], self.page)
            self.assertFalse(job.claim())
            self.tool("pause", task_id=active["id"])
            pending = asyncio.create_task(
                job.verified("search", self.page.url, dict(via="dom"))
            )
            await asyncio.sleep(0.02)
            self.assertFalse(pending.done())
            self.assertEqual(self.engine.request("status")["steps"], [])
            self.engine.request("resume", task_id=active["id"])
            await asyncio.wait_for(pending, 1)
            self.page.url += "?q=uno&facet=board"
            await job.verified("filter", self.page.url, dict(via="ax"))
            self.page.url = "https://store.arduino.cc/product?view=test#name"
            await job.verified("detail", self.page.url, dict(via="vision"))
            self.assertEqual(self.engine.exchange("extension"), {"phase": "idle"})
        done = self.tool("status", task_id=active["id"])
        self.assertEqual(done["phase"], "done")
        self.assertEqual([s["via"] for s in done["steps"]], ["dom", "ax", "vision"])
        self.assertEqual(done["steps"][-1]["url"], "https://store.arduino.cc/product")
        self.assertEqual(done["latency"]["n"], 3)
        self.assertTrue((self.root / "runs" / (active["id"] + ".json")).exists())

    async def test_stale_worker_and_foreign_receipts_cannot_advance(self):
        task = self.engine.request("run", goal=BOARD)
        with host_lock(self.root, "job-" + task["id"]):
            j = CatalogJob(self.engine, task["id"], self.page)
            j.claim()
            for kind, url in [
                ("filter", self.page.url),
                ("search", "https://other.example/"),
            ]:
                with self.assertRaises(Stopped):
                    await j.verified(kind, url, dict(via="ax"))
            self.tool("stop", task_id=task["id"])
            next_task = self.engine.request("run", goal=BOARD)
            j.fail("Late failure")
            with self.assertRaises(Stopped):
                await j.verified("search", self.page.url, dict(via="dom"))
            self.assertEqual(self.engine.request("status")["id"], next_task["id"])
            self.assertEqual(
                self.tool("status", task_id=task["id"])["phase"], "stopped"
            )

    async def test_no_plugin_no_browser_launch(self):
        standalone = Desktop(self.root, self.chrome)
        with self.assertRaises(Stopped):
            standalone.request("run", goal=AUTHOR)
        self.chrome.assert_not_called()
        self.assertEqual(standalone.request("status")["phase"], "idle")

    async def test_pointer_is_local_opt_in(self):
        for speed, goal, source in (
            ("fast", BOARD, "mcp"),
            ("instant", BOARD, "desktop"),
            ("fast", "Search Apple for iPhone", "desktop"),
        ):
            with self.assertRaises(Stopped):
                self.engine.request(
                    "run", goal=goal, source=source, pointer_speed=speed
                )
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "reflexlab_shop",
                "arguments": {"goal": BOARD, "pointer_speed": "fast"},
            },
        }
        self.assertEqual(rpc(self.engine, request)["error"]["code"], -32602)
        self.launch.assert_not_called()
        task = self.engine.request("run", goal=BOARD, pointer_speed="slow")
        self.assertEqual(task["pointer_speed"], "slow")
        self.engine.request("stop", task_id=task["id"])

    async def test_native_preparation_does_not_show_panel_over_task(self):
        show = Mock()
        with (
            host_lock(self.root, "ready-arduino"),
            host_lock(self.root, "pointer-arduino-normal"),
        ):
            with self.assertRaises(Stopped):
                self.engine.request("run", goal=BOARD, pointer_speed="fast")
            req = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "reflexlab_shop", "arguments": {"goal": BOARD}},
            }
            answer = rpc(self.engine, req, show)["result"]
            self.assertFalse(answer["isError"])
            self.assertEqual(self.engine.request("status")["pointer_speed"], "normal")
            show.assert_not_called()
            self.engine.request("stop", task_id=self.engine.request("status")["id"])
        task = self.engine.request("run", goal=BOARD)
        self.assertNotIn("pointer_speed", task)
        self.engine.request("stop", task_id=task["id"])

    async def test_challenge_cannot_resume_itself(self):
        from reflexlab.catalog_pointer import Verification
        from reflexlab.pointer import Takeover

        t = self.engine.request("run", goal=BOARD, pointer_speed="normal")
        tid = t["id"]
        with host_lock(self.root, "job-" + tid):
            job = CatalogJob(self.engine, tid, self.page)
            job.claim()
            job.native.inspect = AsyncMock(
                side_effect=[Verification("Check"), Takeover("Input"), None]
            )
            waiting = asyncio.create_task(job.checkpoint())
            await asyncio.sleep(0.12)
            self.assertEqual(
                self.engine.request("status")["pause_reason"], "verification"
            )
            self.assertEqual(job.native.inspect.await_count, 1)
            self.assertFalse(waiting.done())
            self.engine.request("resume", task_id=tid)
            await asyncio.sleep(0.12)
            self.assertEqual(self.engine.request("status")["pause_reason"], "takeover")
            self.assertEqual(job.native.inspect.await_count, 2)
            self.assertFalse(waiting.done())
            self.engine.request("resume", task_id=tid)
            await asyncio.wait_for(waiting, 1)
            self.assertNotIn("pause_reason", self.engine.request("status"))
            self.assertEqual(self.engine.request("status")["steps"], [])
            self.engine.request("stop", task_id=tid)

    async def test_stop_wins_during_verification_pause(self):
        from reflexlab.catalog_pointer import Verification

        t = self.engine.request("run", goal=BOARD)
        with host_lock(self.root, "job-" + t["id"]):
            job = CatalogJob(self.engine, t["id"], self.page)
            job.claim("normal")
            job.hold(Verification("Check"))
            waiting = asyncio.create_task(job.checkpoint())
            await asyncio.sleep(0.02)
            self.engine.request("stop", task_id=t["id"])
            with self.assertRaises(Stopped):
                await asyncio.wait_for(waiting, 1)
            self.assertEqual(self.engine.request("status")["phase"], "stopped")

    async def test_disconnected_worker_is_reported(self):
        task = self.engine.request("run", goal=BOARD)
        with host_lock(self.root, "job-" + task["id"]):
            CatalogJob(self.engine, task["id"], self.page).claim()
        self.assertEqual(self.engine.request("status")["phase"], "failed")

    async def test_cancellation_interrupts_a_pending_load(self):
        gate = asyncio.Event()

        async def wait_for_load(*args):
            gate.set()
            await asyncio.Event().wait()

        task = self.engine.request("run", goal=BOARD)
        with patch("reflexlab.desktop_catalog.open_start", wait_for_load):
            worker = asyncio.create_task(
                operate(self.engine, self.page, task["id"], None)
            )
            await asyncio.wait_for(gate.wait(), 1)
            self.tool("stop", task_id=task["id"])
            await asyncio.wait_for(worker, 1)
        self.assertEqual(self.engine.request("status")["phase"], "stopped")
        self.assertEqual(self.engine.request("status")["steps"], [])

    async def test_prepared_window_accepts_only_its_own_site(self):
        with host_lock(self.root, "ready-gutenberg"):
            task = self.engine.request("run", goal=BOARD)
            self.assertFalse(task["prepared"])
            self.engine.request("stop", task_id=task["id"])

        async def no_match(page, goal, vision, *, limit, control, adaptive):
            self.assertFalse(adaptive)
            self.assertEqual(goal, as_goal(catalog_plan(BOARD)))
            return dict(ok=False, error="No unique result.", lookups=[dict(via=None)])

        with patch("reflexlab.desktop_catalog.run", no_match):
            worker = asyncio.create_task(
                serve_prepared(self.engine, self.page, "arduino", None, seconds=1)
            )
            await asyncio.sleep(0)
            task = self.engine.request("run", goal=BOARD)
            self.assertTrue(task["prepared"])
            await asyncio.wait_for(worker, 1.5)
        self.assertEqual(self.launch.call_count, 1)
        result = self.tool("status", task_id=task["id"])
        self.assertEqual(result["phase"], "failed")
        self.assertEqual(result["failed_step"]["action"], "search")
        self.assertEqual(result["error"], "No unique result.")
