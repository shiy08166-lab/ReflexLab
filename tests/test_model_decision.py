"""No paid calls. Exercise the real adapter against an in-memory choice response."""

import json
import unittest
from unittest.mock import MagicMock, Mock, patch

from reflexlab.model_language import PlanningTrace
from reflexlab.modeling import Feature, plan
from reflexlab.models import Decision, Stopped
from reflexlab.providers import ModelDecision, QWEN
from scripts.sculta_plan import compile_design


BASE = "Build a 110 x 70 x 10 mm plate. "
UNKNOWN = "Machine a shallow well 28 x 16 x 3 mm at (15, -5)."


class DecisionTests(unittest.TestCase):
    def test_local_and_impossible_requests_never_load_a_key(self):
        key = Mock(side_effect=AssertionError("Should be local"))
        chooser = ModelDecision(key)
        info = compile_design(
            BASE + "Place five 2 mm holes around a ring of radius 23 mm.",
            decision=chooser,
        )
        self.assertEqual(info["planning"]["decision_calls"], 0)
        for clause in (
            "Send the drawing to another app.",
            "Machine a shallow well at the center.",
            "Machine a shallow well 28 x 16 x 3 mm at (125, -5).",
            "Cut a pocket 88 x 28 x 11 mm at (0, 0).",
            "Do not place a 2 mm hole at the center.",
            "Drill a blind hole 5 mm in diameter at the center.",
            "Drill a 2 mm hole at the center. Open Finder.",
        ):
            with self.subTest(clause=clause), self.assertRaises(Stopped):
                plan(BASE + clause, decision=chooser)
        key.assert_not_called()

    def test_model_selects_a_validated_local_operation_only(self):
        httpx = MagicMock()
        client = httpx.Client.return_value.__enter__.return_value
        client.post.return_value.json.return_value = {
            "answers": {"button": {"choice": "C2", "confidence": 0.93}}
        }
        key = Mock(return_value="temporary-test-value")
        with patch.dict("sys.modules", {"httpx": httpx}):
            r = compile_design(
                BASE + UNKNOWN + " Drill a 3 mm hole at the center of the pocket.",
                decision=ModelDecision(key),
            )
        self.assertEqual(r["planning"]["decision_calls"], 1)
        self.assertTrue(r["planning"]["decisions"][0]["accepted"])
        self.assertEqual(
            r["operations"][1], dict(kind="Pocket", values=[28, 16, 3, 15, -5])
        )
        self.assertEqual(
            r["operations"][2], dict(kind="Through hole", values=[3, 15, -5])
        )
        key.assert_called_once_with()
        client.post.assert_called_once()
        self.assertEqual(client.post.call_args.args[0], QWEN)
        query = client.post.call_args.kwargs["json"]
        self.assertEqual(query["state"], UNKNOWN.rstrip(".").lower())
        self.assertNotIn(BASE.lower(), json.dumps(query))
        self.assertEqual(
            set(query["questions"]["button"]["criteria"]), {"C1", "C2", "STOP"}
        )
        self.assertNotIn(key.return_value, json.dumps(r))
        self.assertFalse(httpx.Client.call_args.kwargs["follow_redirects"])

    def test_low_confidence_unknown_and_declined_choices_stop_once(self):
        for choice, confidence in (
            ("C2", 0.7),
            ("STOP", 1),
            ("C4", 1),
            ("C1", float("nan")),
            ("C1", True),
        ):
            chooser = Mock()
            chooser.choose.return_value = Decision(choice, confidence, "test", 5)
            trace = PlanningTrace()
            with self.subTest(choice=choice), self.assertRaises(Stopped):
                plan(BASE + UNKNOWN, decision=chooser, trace=trace)
            self.assertFalse(trace.decisions[0]["accepted"])
            self.assertEqual(len(trace.decisions), 1)
            chooser.choose.assert_called_once()
        with self.assertRaises(Stopped):
            plan(BASE + UNKNOWN)

    def test_fallback_cannot_rewrite_numbers_or_override_stock(self):
        chooser = Mock()
        chooser.choose.return_value = Decision("C1", 0.95, "test", 1)
        expected = Feature("Raised pad", (28, 16, 3, 15, -5))
        self.assertEqual(plan(BASE + UNKNOWN, decision=chooser)[1], expected)
        with self.assertRaises(Stopped):
            plan(BASE + UNKNOWN, Feature("Box base", (15, 17, 3)), decision=chooser)
        chooser.choose.assert_called_once()
