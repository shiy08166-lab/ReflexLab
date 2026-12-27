"""End-to-end checks of the model gate. No real endpoints or native input."""

import asyncio
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from reflexlab import live_models as live
from reflexlab.desktop import Desktop, host_lock
from reflexlab.desktop_bridge import rpc
from reflexlab.desktop_catalog import CatalogJob
from reflexlab.drag import SAMPLES
from reflexlab.mac_drag import Job, serve
from reflexlab.models import Stopped

SHOP = "Search Sanmin for Python, filter Traditional Chinese books and open the second result"
DRAG = "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit."
BOARD = 'On Arduino, search for "uno", filter by "Board" and open "Arduino Uno Rev3".'
CONFIG = {
    "method": "arm_models",
    "consent": "one-task",
    "for": "desktop",
    "planner": "chat",
    "plannerURL": "https://planner.example/v1",
    "plannerModel": "custom-plan",
    "plannerKey": "private-planner-key",
    "decision": "systemone",
    "decisionURL": "https://decision.example/v1",
    "decisionModel": "decision-model",
    "decisionKey": "private-decision-key",
}
SEARCH = {
    "url": "https://www.sanmin.com.tw/search?k=Python",
    "categories": ["外文書", "繁體書", "Untrusted extra label"],
}
FILTER = {
    "url": SEARCH["url"] + "&pt=t",
    "selected": "繁體書",
    "products": [
        {"title": "First book", "url": "https://www.sanmin.com.tw/product/index/1"},
        {"title": "Second book", "url": "https://www.sanmin.com.tw/product/index/2"},
    ],
}


def reply(value):
    response = Mock()
    response.json.return_value = value
    return response


def chat(value):
    return reply(dict(choices=[dict(message=dict(content=json.dumps(value)))]))


def choose(index, confidence=0.97):
    return reply(
        dict(answers=dict(button=dict(choice=f"C{index}", confidence=confidence)))
    )


class LiveModels(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.engine = Desktop(self.root, launch_catalog=Mock())
        self.client = Mock()
        self.factory = patch.object(
            live, "_client", return_value=nullcontext(self.client)
        )
        self.factory.start()
        self.addCleanup(self.factory.stop)
        self.addCleanup(self.disconnect)

    def disconnect(self):
        status = self.engine.request("status")
        if status["phase"] in {"paused", "running"}:
            self.engine.request("stop", task_id=status["id"])
        live.configure(self.engine, {"method": "revoke_models"})
        self.until(lambda: not list(self.root.glob("models-*.lock")))

    def until(self, check):
        end = time.monotonic() + 3
        while time.monotonic() < end:
            if result := check():
                return result
            time.sleep(0.005)
        self.fail("Model worker did not reach the expected state")

    def call(self, tool, **arguments):
        return rpc(
            self.engine,
            dict(
                jsonrpc="2.0",
                id=1,
                method="tools/call",
                params=dict(name="reflexlab_" + tool, arguments=arguments),
            ),
        )

    def authorize(self, source="desktop", **params):
        return live.configure(self.engine, CONFIG | {"for": source} | params)

    def begin(self, goal=SHOP):
        return self.engine.request("run", goal=goal, models="live")

    def state(self):
        return self.engine.request("status")

    def test_scoped_one_shot_permission_and_no_agent_configuration(self):
        for args in (
            {"goal": SHOP, "plannerKey": "dummy"},
            {"goal": SHOP, "models": "yes"},
            {"goal": SHOP, "decisionURL": "other"},
        ):
            self.assertIn("error", self.call("shop", **args))
        self.assertIn("error", self.call("arm_models", **CONFIG))
        self.assertTrue(
            self.call("shop", goal=SHOP, models="live")["result"]["isError"]
        )
        self.assertEqual(self.authorize()["model_ready"], "desktop")
        self.assertTrue(
            self.call("shop", goal=SHOP, models="live")["result"]["isError"]
        )
        with self.assertRaises(Stopped):
            self.begin("buy something")
        task = self.engine.request("run", goal=SHOP)
        self.assertNotIn("models", task)
        self.assertEqual(task["model_ready"], "desktop")
        self.engine.request("stop", task_id=task["id"])
        live.configure(self.engine, {"method": "revoke_models"})
        with self.assertRaises(Stopped):
            self.begin()
        self.client.post.assert_not_called()

    def test_local_preflight_failure_keeps_authorization(self):
        self.authorize()
        self.engine.launch = Mock(side_effect=Stopped("No browser"))
        self.engine.launch_catalog.side_effect = Stopped("No catalog")
        with self.assertRaisesRegex(Stopped, "No browser"):
            self.begin()
        with self.assertRaisesRegex(Stopped, "No catalog"):
            self.begin(BOARD)
        with self.assertRaisesRegex(Stopped, "Prepare"):
            self.engine.request("drag", goal=DRAG, models="live")
        self.assertEqual(self.state()["model_ready"], "desktop")
        self.assertEqual(self.state()["phase"], "idle")
        self.client.post.assert_not_called()

    def test_expired_grant_never_dispatches(self):
        with patch.object(live, "TTL", 0.08):
            self.authorize()
            self.until(lambda: self.state()["model_ready"] is None)
            with self.assertRaises(Stopped):
                self.begin()
        self.client.post.assert_not_called()

    def test_wrong_consent_or_missing_endpoint_blocks_arm(self):
        for override in (
            {"consent": "one-sample"},
            {"for": "host"},
            {"decisionURL": ""},
            {"plannerKey": ""},
        ):
            with self.assertRaises(Stopped):
                live.configure(self.engine, CONFIG | override)
            self.assertIsNone(self.state()["model_ready"])
        self.client.post.assert_not_called()

    def test_live_mcp_uses_actual_observations_and_validated_receipts(self):
        intents = ["Search for Python", "Filter by 繁體書", "Open result 2"]
        self.client.post.side_effect = [chat(intents), choose(1), choose(2), choose(2)]
        self.authorize("mcp")
        with self.assertRaises(Stopped):
            self.begin()
        with host_lock(self.root):
            response = self.call("shop", goal=SHOP, models="live")
            task = json.loads(response["result"]["content"][0]["text"])
            self.assertIsNone(task["model_ready"])
            for index, data in enumerate((SEARCH, FILTER, FILTER["products"][1])):

                def dispatch():
                    cmd = self.engine.exchange("owner")
                    return cmd if cmd["phase"] == "running" else None

                cmd = self.until(dispatch)
                self.assertEqual(cmd["index"], index)
                self.assertEqual(self.client.post.call_count, index + 2)
                self.assertNotIn("models", cmd)
                self.engine.exchange(
                    "owner", dict(id=task["id"], index=index, observation=data)
                )
        result = self.state()
        self.assertEqual(result["phase"], "done")
        audit = result["models"]
        self.assertEqual(
            (audit["planner_requests"], audit["decision_requests"]), (1, 3)
        )
        self.assertEqual(
            [s["decision"]["id"] for s in result["steps"]], ["C1", "C2", "C2"]
        )
        self.assertEqual(result["latency"]["n"], 3)
        self.assertGreaterEqual(result["total_ms"], audit["planning_ms"])
        calls = self.client.post.call_args_list
        self.assertIn("Python", calls[0].kwargs["json"]["messages"][0]["content"])
        self.assertEqual([c.kwargs["json"]["state"] for c in calls[1:]], intents)
        self.assertEqual(
            calls[2].kwargs["json"]["questions"]["button"]["criteria"]["C2"],
            "Filter by 繁體書",
        )
        for call in calls:
            self.assertNotIn("Untrusted extra label", str(call.kwargs["json"]))
            self.assertNotIn("www.sanmin.com.tw", str(call.kwargs["json"]))
        public = json.dumps(result) + "".join(
            p.read_text() for p in self.root.rglob("*.json")
        )
        for private in (
            "private-",
            ".example",
            "model_ticket",
            "model_offer",
            "custom-plan",
            "Search for Python",
        ):
            self.assertNotIn(private, public)
        self.assertTrue(
            self.call("shop", goal=SHOP, models="live")["result"]["isError"]
        )

    def test_missing_page_filter_cancels_without_another_request(self):
        self.authorize()
        self.client.post.side_effect = [chat(["search", "filter", "open"]), choose(1)]
        with host_lock(self.root):
            t = self.begin()
            self.until(lambda: self.engine.exchange("owner")["phase"] == "running")
            self.engine.exchange(
                "owner",
                dict(
                    id=t["id"], index=0, observation=SEARCH | {"categories": ["外文書"]}
                ),
            )
        self.assertEqual(self.state()["phase"], "failed")
        self.assertEqual(len(self.state()["steps"]), 1)
        self.assertIn("filter", self.state()["error"])
        self.assertEqual(self.client.post.call_count, 2)

    def test_invalid_plan_never_reaches_decision_or_browser(self):
        self.authorize()
        self.client.post.return_value = chat(["missing two steps"])
        self.begin()
        self.until(lambda: self.state()["phase"] == "failed")
        self.assertEqual(self.engine.exchange("owner"), {"phase": "idle"})
        self.assertEqual(self.state()["models"]["decision_requests"], 0)
        self.assertNotIn("missing two", str(self.state()))
        self.client.post.assert_called_once()

    def test_low_confidence_and_wrong_choices_do_not_fall_back(self):
        for response in (
            choose(1, 0.79),
            choose(2),
            choose(17),
            RuntimeError("sensitive error"),
        ):
            self.client.post.side_effect = [
                chat(["first", "second", "third"]),
                response,
            ]
            self.authorize()
            self.begin()
            self.until(lambda: self.state()["phase"] == "failed")
            self.assertEqual(self.engine.exchange("owner"), {"phase": "idle"})
            self.assertNotIn("sensitive error", str(self.state()))
            self.assertFalse(self.state()["steps"])
            self.assertEqual(self.state()["models"]["decision_requests"], 1)
        self.assertEqual(self.client.post.call_count, 8)

    def test_pause_during_plan_then_stop_discards_late_decision(self):
        entered, release, deciding, finish = [threading.Event() for _ in range(4)]

        def wait(*args, **kwargs):
            if "messages" in kwargs["json"]:
                entered.set()
                release.wait(3)
                return chat(["search", "filter", "open"])
            deciding.set()
            finish.wait(3)
            return choose(1)

        self.client.post.side_effect = wait
        self.authorize()
        with host_lock(self.root):
            ident = self.begin()["id"]
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.engine.exchange("owner")["phase"], "deciding")
            self.engine.request("pause", task_id=ident)
            release.set()
            self.until(lambda: "planning_ms" in self.state()["models"])
            self.assertFalse(deciding.wait(0.045))
            self.engine.request("resume", task_id=ident)
            self.assertTrue(deciding.wait(2))
            self.engine.request("stop", task_id=ident)
            second = self.engine.request("run", goal=SHOP)
            finish.set()
            self.until(lambda: not list(self.root.glob("models-*.lock")))
            self.assertEqual(self.engine.exchange("owner")["id"], second["id"])
            self.assertNotIn("models", self.state())
            self.assertEqual(
                self.engine.request("status", task_id=ident)["phase"], "stopped"
            )

    def test_chat_decision_and_one_step_plan(self):
        self.authorize(decision="chat")
        self.client.post.side_effect = [
            chat(["Search"]),
            chat({"id": "C1", "confidence": 1}),
        ]
        with host_lock(self.root):
            task = self.begin("Search Sanmin for Python")
            self.until(lambda: self.engine.exchange("owner")["phase"] == "running")
            self.engine.exchange(
                "owner", dict(id=task["id"], index=0, observation=SEARCH)
            )
        self.assertEqual(self.state()["phase"], "done")
        self.assertEqual(self.client.post.call_count, 2)
        self.assertEqual(
            self.client.post.call_args_list[1].args[0],
            "https://decision.example/v1/chat/completions",
        )

    def test_drag_decisions_bind_to_prepared_names_before_movement(self):
        async def run():
            pair = SimpleNamespace(
                key=f"session-{self.client.post.call_count}",
                names=SAMPLES,
                finder=object(),
                target=object(),
                validate=lambda _: None,
            )
            with (
                patch("reflexlab.mac_drag.attr", return_value="window"),
                patch.object(
                    Job, "perform", new_callable=AsyncMock, return_value={}
                ) as perform,
            ):
                worker = asyncio.create_task(
                    serve(self.engine, pair, "normal", seconds=2)
                )
                await asyncio.sleep(0)
                res = self.call("drag", goal=DRAG, models="live")
                self.assertFalse(res["result"]["isError"])
                await asyncio.wait_for(worker, 4)
                return [x.args[1] for x in perform.await_args_list]

        self.client.post.side_effect = [
            chat(["Ocean.txt", "Pine.txt", "Coral.txt"]),
            choose(2),
            choose(3),
            choose(1),
        ]
        self.authorize("mcp")
        self.assertEqual(asyncio.run(run()), ["Ocean.txt", "Pine.txt", "Coral.txt"])
        self.assertEqual(self.state()["phase"], "done")
        self.client.post.side_effect = [
            chat(["Ocean.txt", "Pine.txt", "Coral.txt"]),
            choose(1),
        ]
        self.authorize("mcp")
        self.assertEqual(asyncio.run(run()), [])
        self.assertEqual(self.state()["phase"], "failed")

    def test_catalog_worker_waits_at_each_boundary(self):
        async def run():
            task = self.begin(BOARD)
            page = Mock(url="https://store.arduino.cc/search")
            page.context.pages = [page]
            page.is_closed.return_value = False
            with host_lock(self.root, "job-" + task["id"]):
                job = CatalogJob(self.engine, task["id"], page)
                job.claim()
                for index, kind in enumerate(("search", "filter", "detail")):
                    await asyncio.wait_for(job.checkpoint(), 2)
                    self.assertEqual(self.client.post.call_count, index + 2)
                    await job.verified(kind, page.url, {"via": "dom"})

        self.client.post.side_effect = [
            chat(["search", "filter", "open"]),
            choose(1),
            choose(2),
            choose(3),
        ]
        self.authorize()
        asyncio.run(run())
        self.assertEqual(self.state()["phase"], "done")
