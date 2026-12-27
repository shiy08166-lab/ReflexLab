"""Offline checks for the transfer suite, independent of the client planner."""

import tempfile
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

from reflexlab.modeling import ORIGIN
from reflexlab.models import Stopped
from scripts.sculta_bench import execute, finish, summarize
from scripts.sculta_tasks import TASKS as ORIGINAL, distinct_heights, probe
from scripts.sculta_transfer import TASKS, TARGETS, grade, margin


class TransferTests(unittest.TestCase):
    def test_different_designs_and_starting_stock(self):
        self.assertEqual(set(TARGETS), {task.name for task in TASKS})
        self.assertTrue(set(TARGETS).isdisjoint(t.name for t in ORIGINAL))
        self.assertEqual(len({t.prompt for t in TASKS}), 3)
        self.assertEqual([t.stock for t in TASKS], [(112, 68, 16), None, None])
        self.assertEqual([TARGETS[t.name].holes for t in TASKS], [4, 3, 5])

    def test_independent_material_slices(self):
        for name, solid, air in (
            (
                "manifold",
                [(-25, 0, 6), (25, 0, 9), (0, 0, 15), (55, 30, 15)],
                [(-25, 0, 8), (25, 0, 11), (-35, 11, 1), (33, -9, 1), (0, -22, 12)],
            ),
            (
                "saddle",
                [(-40, 6, 20), (36, -7, 15), (0, -12.5, 3)],
                [(-32, 6, 20), (30, -7, 1), (36, -7, 17), (0, 12.5, 2), (0, 0, 5)],
            ),
            (
                "flange",
                [(12, 0, 7), (0, 49, 11), (25, 25, 9)],
                [
                    (0, 0, 6),
                    (12, 0, 11),
                    (36, 0, 1),
                    (-36, 0, 11),
                    (0, 36, 6),
                    (0, -36, 4),
                ],
            ),
        ):
            for expected, points in ((True, solid), (False, air)):
                for pt in points:
                    with self.subTest(design=name, point=pt):
                        self.assertEqual(margin(name, *pt) > 0, expected)
        with self.assertRaises(ValueError):
            margin("other", 0, 0, 1)

    def test_coplanar_noise_and_real_steps(self):
        # Two different near-zero Z values appeared on one planar STL floor.
        first, second = 2**-49, 2**-48
        raw = [first, second, 4, 9, 16, 21]
        self.assertEqual(distinct_heights(raw), [first, 4, 9, 16, 21])
        self.assertEqual(len(raw), 6)
        self.assertEqual(distinct_heights([6, 6 + 1e-12, 6.001]), [6, 6.001])
        self.assertEqual(distinct_heights([0, 8e-10, 16e-10]), [0, 16e-10])

    def test_full_diameter_and_missing_files(self):
        # Detect material beyond the first suite's 35 mm Y extent.
        result = probe(
            [],
            "flange",
            (0, 8),
            material=lambda _, x, y, z: abs(y) - 46,
            x_extent=51,
            y_extent=51,
        )
        self.assertGreater(result["mismatches"], 0)
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(grade("saddle", Path(d))["pass"])

    def test_corrected_step_includes_failed_edit_and_wait(self):
        events = [
            dict(ok=False, action="apply", end_ms=15),
            dict(ok=True, action="apply", end_ms=35),
            dict(ok=True, action="undo", end_ms=80),
            dict(ok=True, action="apply", end_ms=90),
            dict(ok=True, action="export", end_ms=140),
        ]
        studio = Mock(events=events, exported=True)
        grader = Mock(return_value={"pass": True})
        record = finish(TASKS[0], studio, 163, grader=grader)
        grader.assert_called_once_with(TASKS[0].name, studio.folder)
        self.assertEqual(record["total_ms"], 140)
        self.assertEqual(record["steps_ms"], [35, 45, 10, 50])

    def test_failures_count_without_entering_matched_timings(self):
        rows = []
        for client in ("a", "b"):
            for t, ms in zip(TASKS, (10, 30, 260), strict=True):
                ok = client == "b" or ms < 260
                rows.append(
                    dict(
                        task=t.name,
                        prompt=t.prompt,
                        client=client,
                        grade={"pass": ok},
                        success=ok,
                        outcome="verified" if ok else "stopped",
                        total_ms=ms if ok else None,
                        observed_ms=ms if ok else 1,
                        steps_ms=[ms] if ok else [],
                        engine_ms=0.1,
                    )
                )
        s = summarize(rows, tasks=TASKS)
        self.assertEqual(s["matched"], ["manifold", "saddle"])
        self.assertEqual(s["clients"]["a"]["success_rate"], 2 / 3)
        self.assertEqual(s["clients"]["a"]["step"]["n"], 2)
        self.assertEqual(s["clients"]["b"]["step"]["mean_ms"], 100)
        self.assertEqual(s["clients"]["b"]["matched_step"]["mean_ms"], 20)
        with self.assertRaises(ValueError):
            summarize([*rows[:-1], dict(rows[-1], prompt="rewritten")], tasks=TASKS)


class StopTests(unittest.IsolatedAsyncioTestCase):
    @patch("scripts.sculta_bench.operate", new_callable=AsyncMock)
    async def test_no_latency_credit_for_unparsed_requests(self, operate):
        page = Mock(url=ORIGIN + "/")
        studio = Mock(started=None, events=[], exported=False)
        operate.side_effect = Stopped("Unsupported modeling instruction.")
        row = await execute(
            page, studio, ORIGINAL[0], "reflexlab", grader=lambda *args: {"pass": False}
        )
        operate.assert_awaited_once_with(page, ORIGINAL[0].prompt)
        self.assertFalse(row["success"])
        self.assertEqual(row["outcome"], "stopped")
        self.assertEqual(row["stop_reason"], "unsupported_instruction")
        self.assertIsNone(row["total_ms"])
        self.assertFalse(row["steps_ms"])
