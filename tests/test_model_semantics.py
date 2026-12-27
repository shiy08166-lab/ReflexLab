"""Offline routing checks. No Sculta benchmark prompts or paid calls."""

import asyncio
import threading
import unittest
from unittest.mock import Mock, patch

from reflexlab.model_language import PlanningTrace, plan
from reflexlab.model_semantics import DecisionCache
from reflexlab.modeling import predict_while_reading
from reflexlab.models import Candidate, Decision, Stopped
from reflexlab.providers import ModelDecision


BASE = "Build a 124 x 72 x 15 mm plate. "
AMBIGUOUS = "Machine a flat hollow 14 x 18 x 4 mm at (1, 3)."


def fake(confidence=0.96, **kwargs):
    chooser = ModelDecision(**kwargs)
    chooser.choose = Mock(return_value=Decision("C2", confidence, "mock", 8.0))
    return chooser


class SemanticTests(unittest.TestCase):
    def test_local_families_with_independent_dimensions(self):
        chooser = fake()
        for noun in ("indentation", "pit", "impression", "imprint"):
            for w, h in ((12, 9), (17, 23), (25, 11)):
                trace = PlanningTrace()
                edit = f"Mill a rectangular {noun} {w} x {h} mm, 3 mm deep at (7, -4)."
                last = plan(BASE + edit, decision=chooser, trace=trace)[-1]
                self.assertEqual((last.kind, last.values), ("Pocket", (w, h, 3, 7, -4)))
                self.assertEqual(trace.summary()["semantic_hits"], 1)
                self.assertEqual(trace.summary()["decision_calls"], 0)
        for noun in ("extrusion", "projection", "ridge", "protrusion"):
            items = plan(
                BASE
                + f"Place two rectangular {noun}s 8 x 11 x 4 mm in a row with 38 mm pitch at (5,0).",
                decision=chooser,
            )
            self.assertEqual([i.kind for i in items[1:]], ["Raised pad"] * 2)
            self.assertEqual([i.center for i in items[1:]], [(-14, 0), (24, 0)])
        for noun in ("aperture", "port", "opening"):
            item = plan(
                BASE + f"Drill a 4 mm through {noun} at (5,3).", decision=chooser
            )[-1]
            self.assertEqual((item.kind, item.values), ("Through hole", (4, 5, 3)))
        chooser.choose.assert_not_called()

    def test_conflicts_and_invalid_geometry_do_not_trigger_a_call(self):
        chooser = fake()
        for command in (
            "Cut a rectangular extrusion 12 x 10 x 3 mm at (0,0).",
            "Mill a square pit 15 x 8 mm, 2 mm deep at (0,0).",
            "Machine a rectangular indentation 21 x 16 mm, 18 mm deep at the center.",
            "Add a rectangular ridge 21 x 14 x 3 mm at (100, 0).",
            "Drill a blind port 4 mm in diameter at (0,3).",
            "Machine a rectangular dome 15 x 17 mm, 3 mm deep at (0,0).",
            "Carve a rectangular pit at the center.",
            AMBIGUOUS + " Close all tabs.",
        ):
            with self.subTest(command=command), self.assertRaises(Stopped):
                plan(BASE + command, decision=chooser)
        chooser.choose.assert_not_called()

    def test_single_candidate_is_insufficient_for_local_guess(self):
        for term in ("fixture", "ridgelet", "unclassified"):
            with self.assertRaises(Stopped):
                plan(BASE + f"Mill a rectangular {term} 13 x 9 mm, 2 mm deep at (0,0).")


class CacheTests(unittest.TestCase):
    def test_fresh_chooser_and_cache_revalidation(self):
        agent = fake()
        cold = PlanningTrace()
        original = plan(BASE + AMBIGUOUS, decision=agent, trace=cold)
        self.assertEqual(
            (cold.cache_hits, cold.cache_misses, len(cold.decisions)), (0, 1, 1)
        )
        warm = PlanningTrace()
        self.assertEqual(
            plan(BASE + AMBIGUOUS.upper(), decision=agent, trace=warm), original
        )
        self.assertEqual(
            (warm.cache_hits, warm.cache_misses, len(warm.decisions)), (1, 0, 0)
        )
        self.assertEqual(warm.layouts[0]["via"], "cache")
        with self.assertRaises(Stopped):
            plan("Build a 12 x 8 x 9 mm plate. " + AMBIGUOUS, decision=agent)
        agent.choose.assert_called_once()
        self.assertNotIn("hollow", repr(agent.cache.__dict__))
        fresh = fake()
        plan(BASE + AMBIGUOUS, decision=fresh)
        fresh.choose.assert_called_once()
        agent.cache.clear()
        plan(BASE + AMBIGUOUS, decision=agent)
        plan(BASE + AMBIGUOUS.replace("14", "15"), decision=agent)
        self.assertEqual(agent.choose.call_count, 3)

    def test_model_and_feasible_set_separate_cache_keys(self):
        agent = fake()
        plan(BASE + AMBIGUOUS, decision=agent)
        agent.model = "different-model"
        plan(BASE + AMBIGUOUS, decision=agent)
        # A thin base eliminates the recess option. Never reuse the previous class.
        agent.choose.return_value = Decision("C1", 0.94, "mock", 7)
        thin = plan("Build a 93 x 60 x 3 mm plate. " + AMBIGUOUS, decision=agent)
        self.assertEqual(thin[-1].kind, "Raised pad")
        self.assertEqual(agent.choose.call_count, 3)
        a, b = Candidate("a", "Cut"), Candidate("b", "Raise")
        self.assertNotEqual(
            DecisionCache.key("m", "x", [a, b]), DecisionCache.key("m", "x", [b, a])
        )

    def test_no_cache_on_uncertain_or_invalid_plans(self):
        for chooser in (fake(0.82), fake(cache=False)):
            for _ in range(2):
                plan(BASE + AMBIGUOUS, decision=chooser)
            self.assertEqual(chooser.choose.call_count, 2)
        chooser = fake()
        with self.assertRaises(Stopped):
            plan(
                BASE + AMBIGUOUS + " Drill a 5 mm hole at (111,111).", decision=chooser
            )
        plan(BASE + AMBIGUOUS, decision=chooser)
        self.assertEqual(chooser.choose.call_count, 2)
        chooser = fake(0.1)
        for _ in range(2):
            with self.assertRaises(Stopped):
                plan(BASE + AMBIGUOUS, decision=chooser)
        self.assertEqual(chooser.choose.call_count, 2)

    def test_expiry_and_lru(self):
        clock = Mock(return_value=1)
        cache = DecisionCache(capacity=2, ttl=4, clock=clock)
        cache.put(b"a", "Pocket")
        cache.put(b"b", "Raised pad")
        self.assertEqual(cache.get(b"a"), "Pocket")
        cache.put(b"c", "Through hole")
        self.assertIsNone(cache.get(b"b"))
        clock.return_value = 5
        self.assertIsNone(cache.get(b"a"))
        self.assertIsNone(cache.get(b"c"))


class PredictionTests(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_local_draft_does_not_require_stock_or_credentials(self):
        began = threading.Event()
        ready = threading.Event()

        def predict(_):
            began.set()
            self.assertTrue(ready.wait(2))
            return "local"

        async def read():
            self.assertTrue(await asyncio.to_thread(began.wait, 2))
            ready.set()
            return "observed"

        with patch("reflexlab.modeling.prepare", side_effect=predict):
            trace = PlanningTrace()
            result = await predict_while_reading("input", read, trace)
        self.assertEqual(result, ("local", "observed"))
        self.assertTrue(
            0 <= trace.prediction["overlap_ms"] <= trace.prediction["read_stock_ms"]
        )

    async def test_draft_is_discarded_if_visible_stock_is_unavailable(self):
        async def unavailable():
            raise Stopped("No visible base")

        with self.assertRaisesRegex(Stopped, "No visible base"):
            await predict_while_reading(BASE + AMBIGUOUS, unavailable, PlanningTrace())
