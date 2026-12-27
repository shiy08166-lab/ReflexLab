"""Offline checks for the ten-feature suite and decision reporting."""

import unittest
from tempfile import TemporaryDirectory

from scripts.sculta_bench import decision_usage
from scripts.sculta_composition import TASKS, TARGETS, boundaries, grade, margin
from scripts.sculta_tasks import TASKS as ORIGINAL
from scripts.sculta_transfer import TASKS as TRANSFER


class CompositionGeometry(unittest.TestCase):
    def test_new_prompts_and_starting_states(self):
        old = {t.prompt for t in ORIGINAL + TRANSFER}
        self.assertTrue(old.isdisjoint(t.prompt for t in TASKS))
        self.assertEqual({t.name for t in TASKS}, set(TARGETS))
        self.assertEqual([t.stock for t in TASKS], [(136, 92, 12), None, None])
        with TemporaryDirectory() as folder:
            for t in TASKS:
                self.assertFalse(grade(t.name, folder)["pass"])

    def test_sensor_floor_and_grid(self):
        for x in (-55, 0, 55):
            for y in (-33, 33):
                self.assertLess(margin("sensor", x, y, 2), 0)
                self.assertGreater(margin("sensor", x + 4, y, 2), 0)
        self.assertGreater(margin("sensor", 0, 0, 6), 0)
        self.assertLess(margin("sensor", 0, 0, 8), 0)
        self.assertLess(margin("sensor", 28, 5, 4), 0)
        self.assertGreater(margin("sensor", 28, -5, 4), 0)

    def test_rail_interpolation_and_different_bores(self):
        for x, y, radius in ((-46, -18, 3), (-2, 0, 4.5), (42, 18, 6)):
            self.assertLess(margin("rail", x + radius - 0.1, y, 16), 0)
            self.assertGreater(margin("rail", x + radius + 0.1, y, 16), 0)
        self.assertLess(margin("rail", -44, 23, 2), 0)
        self.assertGreater(margin("rail", -36, 23, 2), 0)
        self.assertLess(margin("rail", -36, 23, 7), 0)

    def test_pocket_wall_between_grid_probes(self):
        # One wall of the lower left pocket, rounded to editor precision.
        def check(delta):
            y = -27.97 + 7 + delta
            a, b, c, d = [
                (x, y, z)
                for x, z in ((-33.24, 8), (-15.24, 8), (-15.24, 14), (-33.24, 14))
            ]
            return boundaries("carousel", [(a, b, c), (a, c, d)])

        for offset in (0, 0.01, 0.03, 0.25):
            result = check(offset)
            self.assertEqual(result["samples"], 18)
            self.assertEqual(result["outside"] > 0, offset > 0.02)
        self.assertLess(margin("carousel", -10, 4, 18), 0)
        self.assertGreater(margin("carousel", -2, 4, 18), 0)
        self.assertGreater(margin("carousel", 20.31, 21.5, 6), 0)
        self.assertLess(margin("carousel", 20.31, 21.5, 10), 0)


class DecisionUsage(unittest.TestCase):
    def test_count_once_per_task_and_include_rejected_decisions(self):
        def row(*accepted):
            return dict(
                client="reflexlab",
                success=all(accepted),
                planner=dict(
                    decision_calls=len(accepted),
                    decisions=[dict(accepted=x) for x in accepted],
                ),
            )

        external = {"client": "manual", "planner": None}
        self.assertIsNone(decision_usage([external])["task_intervention_rate"])
        self.assertEqual(
            decision_usage([row(True, True), row(), row(False), external]),
            dict(
                attempts=3,
                interventions=2,
                task_intervention_rate=2 / 3,
                decision_calls=3,
                accepted=2,
            ),
        )
        with self.assertRaises(ValueError):
            decision_usage([dict(client="reflexlab", planner=None)])
        with self.assertRaises(ValueError):
            decision_usage(
                [dict(client="reflexlab", planner=dict(decision_calls=2, decisions=[]))]
            )
