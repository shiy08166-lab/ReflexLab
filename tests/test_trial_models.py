"""Offline contract tests for the desktop model picker."""

import json
import os
import unittest
from unittest.mock import Mock, patch

from reflexlab.models import Stopped
from reflexlab.tasks import TASKS
from reflexlab.trial_demo import provider_demo
from reflexlab.trial_models import InvalidModel, model_pair

REQUEST = {
    "consent": "one-sample",
    "workspace": "token-plan",
    "planner": "chat",
    "plannerKey": "sample-planner",
    "plannerURL": "https://planner.example/api/v1/",
    "plannerModel": "lab/planner-2",
    "decision": "chat",
    "decisionKey": "sample-decision",
    "decisionURL": "https://decision.example/v1",
    "decisionModel": "small:latest",
}


def chat(content):
    return {"choices": [{"message": {"content": json.dumps(content)}}]}


def response(body):
    reply = Mock()
    reply.json.return_value = body
    return reply


class ModelPickerTests(unittest.TestCase):
    def test_independent_roles_and_wire_formats(self):
        stages = TASKS[0].stages
        for planner in ("deepseek", "chat"):
            for decision in ("qwen", "chat", "systemone"):
                with self.subTest(planner=planner, decision=decision):
                    req = REQUEST | dict(planner=planner, decision=decision)
                    client = Mock()
                    replies = [chat([stage.reference_intent for stage in stages])]
                    for stage in stages:
                        choice = f"C{stage.labels.index(stage.correct_label) + 1}"
                        replies.append(
                            chat(dict(id=choice, confidence=0.97))
                            if decision == "chat"
                            else {
                                "answers": {
                                    "button": dict(choice=choice, confidence=0.97)
                                }
                            }
                        )
                    client.post.side_effect = [response(data) for data in replies]
                    result = provider_demo(req, client)
                    self.assertEqual((result["passed"], result["verified"]), (1, 3))
                    self.assertEqual(client.post.call_count, 4)
                    for i, call in enumerate(client.post.call_args_list):
                        role = "decision" if i else "planner"
                        kind = req[role]
                        url = {
                            "deepseek": "https://api.deepseek.com/chat/completions",
                            "qwen": "https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/systemone",
                            "systemone": "https://decision.example/v1/systemone",
                            "chat": req[role + "URL"].rstrip("/") + "/chat/completions",
                        }[kind]
                        self.assertEqual(call.args, (url,))
                        self.assertEqual(
                            call.kwargs["headers"],
                            {"Authorization": "Bearer " + req[role + "Key"]},
                        )
                        payload = call.kwargs["json"]
                        expected = {
                            "deepseek": "deepseek-flash",
                            "qwen": "decision-model",
                        }.get(kind, req[role + "Model"])
                        self.assertEqual(payload["model"], expected)
                        self.assertNotIn("sample-", json.dumps([payload, result]))
                        if kind == "chat":
                            self.assertEqual(set(payload), {"model", "messages"})
                            prompt = payload["messages"][0]["content"]
                            if i:
                                self.assertIn(stages[i - 1].reference_intent, prompt)
                                for label in stages[i - 1].labels:
                                    self.assertIn(label, prompt)
                            else:
                                self.assertIn(TASKS[0].goal, prompt)
                        if kind in ("systemone", "qwen"):
                            self.assertEqual(
                                set(payload), {"model", "state", "questions"}
                            )
                            self.assertEqual(
                                payload["state"], stages[i - 1].reference_intent
                            )

    def test_invalid_settings_stop_both_roles_before_network(self):
        for field, invalid in (
            ("planner", ["systemone", "qwen", None]),
            ("decision", ["deepseek", "", []]),
            ("plannerKey", ["", " invalid", "bad\nheader", "a" * 513]),
            ("decisionModel", [None, "", "unrecognized model", "a" * 161]),
            (
                "decisionURL",
                [
                    None,
                    "http://example.org/v1",
                    "https://user@localhost/v1",
                    "https://example.org/v1?key=example",
                    "https://example.org/v1#fragment",
                    "https://example.org:0/v1",
                    "https://example.org:65536/v1",
                    "https://example.org/../v1",
                    "https://example.org/wrong",
                    "https://example.org/systemone",
                    "http://localhost:11434/v1",
                ],
            ),
        ):
            for value in invalid:
                with self.subTest(field=field, value=value):
                    client = Mock()
                    with self.assertRaises(InvalidModel) as err:
                        provider_demo(REQUEST | {field: value}, client)
                    self.assertEqual(
                        str(err.exception),
                        "planner" if field.startswith("planner") else "decision",
                    )
                    client.post.assert_not_called()

    def test_keyless_loopback_and_explicit_routes(self):
        for host in ("localhost", "127.0.0.1", "[::1]"):
            for kind, path in (
                ("chat", "/chat/completions"),
                ("systemone", "/systemone"),
            ):
                url = f"http://{host}:9100/api{path}"
                _, endpoint = model_pair(
                    REQUEST | dict(decision=kind, decisionURL=url, decisionKey="")
                )
                client = Mock()
                endpoint.send(client, {"model": endpoint.model})
                client.post.assert_called_once_with(
                    url, json={"model": endpoint.model}, headers={}
                )
        for host in ("localhost.example", "127.0.0.2", "10.1.2.3"):
            with self.assertRaises(InvalidModel):
                model_pair(
                    REQUEST | dict(plannerURL=f"http://{host}/v1", plannerKey="")
                )

    def test_custom_roles_never_inherit_preset_keys_or_environment(self):
        with patch.dict(
            os.environ, {"DEEPSEEK_API_KEY": "ambient", "QWEN_API_KEY": "ambient"}
        ):
            for role in ("planner", "decision"):
                request = REQUEST | {"qwen": "old", "deepseek": "old"}
                del request[role + "Key"]
                with self.assertRaises(InvalidModel):
                    model_pair(request)
        summary = repr(model_pair(REQUEST))
        self.assertNotIn("sample-", summary)
        self.assertNotIn(".example", summary)

    def test_unusable_model_output_stops_without_retry(self):
        plan = chat([s.reference_intent for s in TASKS[0].stages])
        for malformed in (
            chat({"id": "C999", "confidence": 1}),
            chat({"id": "C1", "confidence": True}),
            chat({"id": "C1", "confidence": 4}),
            {"choices": []},
            {"choices": [{"message": {"content": "not JSON"}}]},
        ):
            client = Mock()
            client.post.side_effect = [response(plan), response(malformed)]
            with self.assertRaises(Stopped):
                provider_demo(REQUEST, client)
            self.assertEqual(client.post.call_count, 2)
        for malformed in (chat(["only one"]), chat({}), {"choices": None}):
            client = Mock()
            client.post.return_value = response(malformed)
            with self.assertRaises(Stopped):
                provider_demo(REQUEST, client)
            self.assertEqual(client.post.call_count, 1)
