import math
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock

from reflexlab.modeling import Feature, plan
from reflexlab.models import Stopped
from reflexlab.sculta import ORIGIN, Studio, read_feature, solid
from scripts.sculta_bench import finish, stock_for, summarize
from scripts.sculta_tasks import TASKS, grade, margin, probe, topology, triangles


class ModelingTests(unittest.TestCase):
    def test_dimensions_and_relative_centers(self):
        items = plan(
            "Make a box base 103.5 x 50 x 7 mm. Add a raised pad 24 x 20 x 9 mm at X 18, Y -7. Drill a through hole 9.5 mm in diameter at the center of the pad."
        )
        self.assertEqual(items[0].values, (103.5, 50, 7))
        self.assertEqual(items[-1], Feature("Through hole", (9.5, 18, -7)))
        code = solid(items)
        self.assertIn("add(box(", code)
        self.assertIn("cut(cyl(4.75,18.0,", code)

    def test_edit_requires_matching_stock(self):
        task = TASKS[1]
        self.assertEqual(
            [f.kind for f in plan(task.prompt, stock_for(task))],
            ["Pocket", "Through hole"],
        )
        for stock in (None, Feature("Box base", (96, 63, 12))):
            with self.assertRaises(Stopped):
                plan(task.prompt, stock)
        with self.assertRaises(Stopped):
            plan(TASKS[0].prompt, stock_for(task))

    def test_unsupported_or_ambiguous_instruction_is_rejected(self):
        base = "Create a rectangular base 30 x 40 x 5 mm."
        for goal in (
            "",
            base + " Open Finder.",
            base + " " + base,
            base + " Drill a through hole 2 mm in diameter at the center of the pad.",
        ):
            with self.assertRaises(Stopped):
                plan(goal)

    def test_numeric_input_only(self):
        self.assertEqual(
            read_feature("Pocket", "32.5, 25, 6, −4, 0").values, (32.5, 25, 6, -4, 0)
        )
        for label, args in (
            ("Round base", "2, 12, 88"),
            ("Pocket", "1 2 3"),
            ("Through hole", "-10 2 3"),
            ("Through hole", "3 nan 4"),
            ("Box base", "3 4 999"),
            ("Other", "4"),
            ("Box base", "4 4 4 | cut(box(3,3,3))"),
        ):
            with self.assertRaises(Stopped):
                read_feature(label, args)

    def test_feature_order_and_pocket_floor(self):
        f = Feature("Box base", (8, 9, 10))
        p = Feature("Pocket", (4, 5, 10, 0, 0))
        for seq in ([], [p], [f, f], [f, p], [f] + [p] * 10):
            with self.assertRaises(Stopped):
                solid(seq)

    def test_ui_restrictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = Mock()
            app = Studio(Path(tmp) / "new", client)
            page = Mock(url=ORIGIN + "/")
            source = dict(page=page, frame=page.main_frame)
            with self.assertRaises(Stopped):
                app.submit(source, "apply", "Box base", "4 5 6")
            app.started = 1
            error = app.submit(source, "apply", "Box base", "2 3 ?")
            self.assertTrue(error["message"].startswith("Check"))
            self.assertEqual(app.items, [])
            self.assertFalse(app.events[0]["ok"])
            self.assertNotIn("?", str(app.events))
            with self.assertRaises(Stopped):
                app.submit(dict(page=page, frame=None), "export")
            app.exported = True
            with self.assertRaises(Stopped):
                app.submit(source, "export")
            client.call.assert_not_called()

    def test_partial_artifacts_and_ui_alone_do_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            studio = Studio(Path(tmp) / "new", Mock())
            studio.exported = True
            studio.events = [dict(action="export", ok=True, end_ms=50)]
            record = finish(TASKS[0], studio, 55)
            self.assertFalse(record["success"])
            self.assertIsNone(record["total_ms"])
            self.assertEqual(record["steps_ms"], [])
            (studio.folder / "part.stl").write_bytes(bytes(84))
            self.assertFalse(grade("mount", studio.folder)["pass"])


class MeshTests(unittest.TestCase):
    def test_tetrahedron_winding_volume_and_open_edge(self):
        o, a, b, c = (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)
        faces = [(o, b, a), (o, a, c), (o, c, b), (a, b, c)]
        info = topology(faces)
        self.assertTrue(info["connected"] and info["closed"])
        self.assertEqual(info["euler"], 2)
        self.assertAlmostEqual(info["volume_mm3"], 1 / 6, places=5)
        self.assertFalse(topology(faces[:-1])["closed"])
        self.assertFalse(topology(faces + faces[:1])["closed"])
        self.assertFalse(topology(faces[:-1] + [(b, a, c)])["closed"])

    def test_invalid_stl(self):
        nan_face = struct.pack("<12fH", math.nan, *([0] * 12))
        for blob in (b"", bytes(84), bytes(80) + struct.pack("<I", 4) + nan_face * 4):
            with self.assertRaises(ValueError):
                triangles(blob)
        with self.assertRaises(ValueError):
            topology([((0, 0, 0), (1, 0, 0), (2, 0, 0))])

    def test_probes_distinguish_holes_pocket_and_pad(self):
        for name, point, inside in (
            ("spacer", (0, 0, 5), False),
            ("spacer", (25, 0, 5), True),
            ("tray", (0, 0, 3), True),
            ("tray", (0, 0, 8), False),
            ("tray", (18, -6, 3), False),
            ("mount", (-18, 4, 20), False),
            ("mount", (-9, 4, 20), True),
            ("mount", (28, 0, 4), False),
        ):
            self.assertEqual(margin(name, *point) > 0, inside)
        self.assertGreater(probe([], "spacer", (0, 10))["mismatches"], 0)

    def test_timing_uses_only_successes_and_complete_pairs(self):
        def row(i, k, ok):
            return dict(
                task=TASKS[i].name,
                prompt=TASKS[i].prompt,
                client=k,
                success=ok,
                outcome="verified" if ok else "invalid",
                grade={"pass": ok},
                steps_ms=[i + 1] if ok else [],
                total_ms=i + 1 if ok else None,
                observed_ms=i + 1,
                engine_ms=0.1,
            )

        rows = [row(i, k, k == "a" or i != 2) for i in range(3) for k in ("a", "b")]
        summary = summarize(rows)
        self.assertEqual(summary["matched"], ["spacer", "tray"])
        self.assertEqual(summary["clients"]["a"]["task"]["mean_ms"], 2)
        self.assertEqual(summary["clients"]["b"]["verified"], 2)
        self.assertEqual(summary["clients"]["b"]["matched_task"]["mean_ms"], 1.5)
        for bad in (
            rows[:-1],
            rows + [rows[0]],
            rows[:-1] + [dict(rows[-1], total_ms=0)],
        ):
            with self.assertRaises(ValueError):
                summarize(bad)
