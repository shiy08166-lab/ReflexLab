"""Local drag control and evidence checks without sending native input."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from reflexlab.desktop import Desktop, atomic, host_lock
from reflexlab.desktop_bridge import rpc
from reflexlab.drag import SAMPLES, check_names, drag_plan, expected_text
from reflexlab.mac_drag import DragInput, Job, serve
from reflexlab.models import Stopped
from reflexlab.pointer import Takeover

GOAL = "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit."
FILES = ["Ocean.txt", "Pine.txt", "Coral.txt"]


class Commands(unittest.TestCase):
    def test_languages_and_order(self):
        self.assertEqual(drag_plan(GOAL)["files"], FILES)
        sentence = (
            "从 Finder 的 RL-Files 窗口依次把 Ocean.txt、Pine.txt、Coral.txt 逐个拖到右侧文本编辑的 RL-List 文稿末尾。"
            "只用鼠标拖拽，每次确认路径出现后再拖下一个，完成后停止，不操作其他窗口。"
        )
        self.assertEqual(drag_plan(sentence), drag_plan(GOAL))
        self.assertEqual(
            drag_plan("Drag One.txt from Finder to RL-List in TextEdit")["count"], 1
        )
        self.assertEqual(
            drag_plan("Drag B.txt and A.txt from Finder to RL-List in TextEdit")[
                "files"
            ],
            ["B.txt", "A.txt"],
        )

    def test_reject_paths_duplicates_and_extra_instructions(self):
        for arg in (
            [],
            ["../file.txt"],
            [".key.txt"],
            ["A.txt", "a.txt"],
            ["a.txt"] * 4,
            ["a.pdf"],
            ["a\0.txt"],
        ):
            with self.assertRaises(Stopped):
                check_names(arg)
        for goal in (
            GOAL + " Delete originals",
            GOAL.replace("RL-List", "other"),
            GOAL.replace("Ocean.txt", "/a.txt"),
            GOAL.replace("Pine", "Coral"),
            None,
        ):
            with self.assertRaises(Stopped):
                drag_plan(goal)

    def test_crossing_either_prepared_window_edge(self):
        pair = SimpleNamespace(finder=object(), target=object())
        device = SimpleNamespace(pair=pair)
        for window in (pair.finder, pair.target):
            with (
                patch("reflexlab.mac_drag.hit", return_value=window),
                patch("reflexlab.mac_drag.attr") as attr,
            ):
                DragInput._check_drag(device, (800, 300))
                attr.assert_not_called()
            with (
                patch("reflexlab.mac_drag.hit", return_value=object()),
                patch("reflexlab.mac_drag.attr", return_value=window),
            ):
                DragInput._check_drag(device, (800, 300))

    def test_an_unrelated_window_or_missing_owner_still_stops_drag(self):
        device = SimpleNamespace(pair=SimpleNamespace(finder=object(), target=object()))
        for owner in (None, object()):
            with (
                patch("reflexlab.mac_drag.hit", return_value=object()),
                patch("reflexlab.mac_drag.attr", return_value=owner),
                self.assertRaises(Takeover),
            ):
                DragInput._check_drag(device, (800, 300))

    def test_path_overlay_detected_before_down(self):
        class Device:
            pair = SimpleNamespace(drop=(900, 100))

            def check(self):
                pass

            def _check_drag(self, pt):
                if 400 <= pt[0] <= 500:
                    raise Takeover("covered")

        with self.assertRaises(Takeover):
            DragInput.check_path(Device(), (100, 100))

    def test_exact_document(self):
        self.assertEqual(expected_text("Start\n", ["/a", "/b"]), "Start\n/a/b")
        self.assertNotEqual(
            expected_text("", FILES), expected_text("", reversed(FILES))
        )


class Control(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.engine = Desktop(self.root)
        self.pair = SimpleNamespace(
            key="workspace",
            names=SAMPLES,
            finder=object(),
            target=object(),
            validate=lambda names: None,
        )

    def call(self, op="drag", **args):
        return rpc(
            self.engine,
            dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name="reflexlab_" + op, arguments=args),
            ),
        )

    def test_local_opt_in(self):
        self.assertTrue(self.call(goal=GOAL)["result"]["isError"])
        self.assertTrue(self.call("shop", goal=GOAL)["result"]["isError"])
        self.assertIn("error", self.call(goal=GOAL, x="1"))
        self.assertIn("error", self.call(goal=GOAL, pointer_speed="fast"))
        self.assertEqual(self.engine.request("status")["phase"], "idle")

    def test_only_admit_matching_preparations(self):
        atomic(
            self.root / "drag-ready.json",
            dict(id="session", speed="slow", files=SAMPLES),
        )
        self.assertIsNone(self.engine.drag_ready())
        with host_lock(self.root, "drag-ready"):
            self.assertTrue(
                self.call(goal=GOAL.replace("Pine", "Other"))["result"]["isError"]
            )
            with self.assertRaises(Stopped):
                self.engine.request("drag", goal=GOAL, pointer_speed="fast")
            task = json.loads(self.call(goal=GOAL)["result"]["content"][0]["text"])
            self.assertEqual(task["pointer_speed"], "slow")
            self.assertNotIn("drag_session", task)
            self.assertIsNone(self.engine.drag_ready())
            self.assertTrue(self.call(goal=GOAL)["result"]["isError"])
            self.assertEqual(self.engine.exchange("extension"), dict(phase="idle"))
            for op, phase in [
                ("pause", "paused"),
                ("resume", "running"),
                ("stop", "stopped"),
            ]:
                self.assertEqual(
                    self.engine.request(op, task_id=task["id"])["phase"], phase
                )

    def test_cause_survives_status_but_clears_on_explicit_resume(self):
        atomic(
            self.root / "drag-ready.json",
            dict(id="session", speed="rapid", files=SAMPLES),
        )
        with host_lock(self.root, "drag-ready"):
            task = self.engine.request("drag", goal=GOAL)
        self.engine.request("pause", task_id=task["id"])
        paused = self.engine._load()
        paused.update(pause_reason="takeover", takeover_cause="position")
        self.engine._save(paused)
        view = self.engine.request("status", task_id=task["id"])
        self.assertEqual(view["takeover_cause"], "position")
        resumed = self.engine.request("resume", task_id=task["id"])
        self.assertNotIn("takeover_cause", resumed)
        self.assertNotIn("pause_reason", resumed)

    async def test_one_workspace_one_task(self):
        with (
            patch("reflexlab.mac_drag.attr", return_value="window"),
            patch.object(
                Job, "perform", new_callable=AsyncMock, return_value={"drags": 1}
            ) as perform,
        ):
            worker = asyncio.create_task(
                serve(self.engine, self.pair, "normal", seconds=1)
            )
            await asyncio.sleep(0)
            task = self.engine.request("drag", goal=GOAL, pointer_speed="normal")
            await asyncio.wait_for(worker, 2)
            state = self.engine.request("status", task_id=task["id"])
            self.assertEqual(state["phase"], "done")
            self.assertEqual([s["label"] for s in state["steps"]], FILES)
            self.assertEqual(perform.await_count, 3)
            self.assertTrue(self.call(goal=GOAL)["result"]["isError"])
            self.assertNotIn(str(self.root), json.dumps(state))

    async def test_stop_blocks_all_later_drops(self):
        async def interrupt(i, name):
            self.engine.request("stop", task_id=self.engine.request("status")["id"])
            return {}

        with (
            patch("reflexlab.mac_drag.attr", return_value="window"),
            patch.object(Job, "perform", side_effect=interrupt) as perform,
        ):
            worker = asyncio.create_task(
                serve(self.engine, self.pair, "normal", seconds=1)
            )
            await asyncio.sleep(0)
            self.engine.request("drag", goal=GOAL)
            await asyncio.wait_for(worker, 2)
            self.assertEqual(self.engine.request("status")["phase"], "stopped")
            self.assertEqual(perform.await_count, 1)

    async def test_expired_window_does_not_admit_task(self):
        await serve(self.engine, self.pair, "fast", seconds=0)
        self.assertIsNone(self.engine.drag_ready())
        self.assertFalse((self.root / "drag-ready.json").exists())
