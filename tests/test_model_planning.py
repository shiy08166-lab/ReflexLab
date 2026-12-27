"""Generated geometric checks use independent inputs and no benchmark definitions."""

import math
import unittest

from reflexlab.model_geometry import Feature, Layout
from reflexlab.modeling import plan
from reflexlab.models import Stopped
from scripts.sculta_plan import compile_design


class LayoutTests(unittest.TestCase):
    def test_rotated_circles_across_feature_types(self):
        for kind, phrase in (
            ("Through hole", "2 mm holes"),
            ("Raised pad", "pads 2 x 3 x 2 mm"),
            ("Pocket", "pockets 3 x 2 x 1 mm"),
        ):
            for n in range(2, 10):
                for radius in (12, 23.5, 35):
                    for angle in (-46, 0, 12.5, 170):
                        with self.subTest(kind=kind, n=n, radius=radius, angle=angle):
                            text = (
                                "Make a 140 x 114 x 8 mm plate. "
                                f"Place {n} {phrase} evenly spaced around a ring with radius "
                                f"{radius} mm centered at (-5, 7), starting at {angle} degrees."
                            )
                            edits = plan(text)[1:]
                            self.assertEqual(len(edits), n)
                            self.assertEqual(len({f.center for f in edits}), n)
                            for i, item in enumerate(edits):
                                self.assertEqual(kind, item.kind)
                                phi = math.radians(angle + i * 360 / n)
                                target = (
                                    -5 + radius * math.cos(phi),
                                    7 + radius * math.sin(phi),
                                )
                                self.assertLess(math.dist(item.center, target), 0.00708)

    def test_pitch_diameter_equals_twice_radius(self):
        msg = "Create a circular plate 85 mm in diameter and 8 mm thick. Add seven 2 mm holes "
        a = plan(msg + "on a 48 mm diameter pitch circle centered on the plate.")
        b = plan(msg + "around a ring with a radius of 24 mm.")
        self.assertEqual(a, b)
        self.assertEqual(a[1].center, (24, 0))

    def test_axes_and_negative_start(self):
        msg = "Form a 66 x 58 x 7 mm plate. Arrange two pads 8 x 6 x 3 mm "
        a = plan(
            msg + "on a 16 mm radius circle centered at (3, -2), along both Y axes."
        )
        b = plan(
            msg + "around a ring of 32 mm diameter centered at (3, -2), starting at -Y."
        )
        self.assertEqual([f.center for f in a[1:]], [(3, 14), (3, -18)])
        self.assertEqual(a[1:], b[1:][::-1])

    def test_line_pitch_and_endpoints(self):
        msg = "Build a 120×85×14 mm plate, then drill three bores 3 mm in diameter "
        self.assertEqual(
            [f.center for f in plan(msg + "in a line from (-8, -9) to (18, 23).")[1:]],
            [(-8, -9), (5, 7), (18, 23)],
        )
        a = plan(msg + "in a column with 12 mm pitch centered at X 8, Y -1.")
        b = plan(msg + "along Y spaced 12 mm apart at (8, -1).")
        self.assertEqual(a, b)
        self.assertEqual([f.center for f in a[1:]], [(8, -13), (8, -1), (8, 11)])

    def test_grid_edge_constraints_and_rotation(self):
        msg = "Use a 120 x 80 x 8 mm plate. Place six 4 mm holes in a 3 x 2 grid with "
        a = plan(msg + "centers 10 mm from each edge.")
        b = plan(msg + "50 x 60 mm spacing.")
        self.assertEqual(a, b)
        self.assertEqual(a[1].center, (-50, -30))
        self.assertEqual(a[-1].center, (50, 30))
        c = plan(msg + "16 x 10 mm pitch centered at (-3, 4), rotated by 90 degrees.")
        self.assertEqual(c[1].center, (2, -12))
        self.assertEqual(c[-1].center, (-8, 20))

    def test_composed_constraints_and_existing_stock(self):
        base = Feature("Box base", (140, 90, 12))
        text = (
            "Retain the existing rectangular base 140 x 90 x 12 mm. "
            "Cut three pockets 8 x 12 mm, 4 mm deep in a row with 30 mm pitch at (6, -5). "
            "Drill a 3 mm bore at the centre of the second pocket. "
            "Place a 2 mm hole 11 mm above the previous feature."
        )
        edits = plan(text, base)
        self.assertEqual(len(edits), 5)
        self.assertEqual(edits[-2].center, (6, -5))
        self.assertEqual(edits[-1].center, (6, 6))
        compiled = compile_design(text, base)
        self.assertEqual(compiled["planning"]["decision_calls"], 0)
        self.assertEqual(compiled["source"].count("box("), 4)
        self.assertEqual(compiled["source"].count("cyl("), 2)

    def test_rejects_ambiguous_invalid_or_overlapping_designs(self):
        base = "Make a plate 65 x 40 x 6 mm. "
        for edit in (
            "Drill zero holes 8 mm in diameter at the center.",
            "Add a 4 mm hole at X 39, Y 0.",
            "Add 3 holes 6 mm in diameter in a line from (1, 2) to (1, 2).",
            "Drill three 3 mm bores along X with 2 mm pitch.",
            "Add six holes 3 mm in diameter in a 3 x 3 grid with 10 mm pitch.",
            "Place 4 holes 3 mm in diameter in a 2 x 2 grid with centers 25 mm from each edge.",
            "Add 6 pads 1 x 1 x 4 mm on a 16 mm diameter ring along both X axes.",
            "Drill two 3 mm holes on a circle with radius 15 mm, starting at 0 and 90 degrees.",
            "Drill two 3 mm holes at the center.",
            "Cut a pocket 12 x 18 mm, 6 mm deep at (0,0).",
            "Add two 4 x 5 x 3 mm pads in a row at 10 mm pitch. Drill a 1 mm hole at the center of the pad.",
            "Drill a 4 mm hole at the center. Add a pad 12 x 10 x 3 mm at (0, 0).",
            "Drill a 2 mm hole at the center. Place nine 2 mm holes on a 12 mm radius ring.",
        ):
            with self.subTest(edit=edit), self.assertRaises(Stopped):
                plan(base + edit)
        with self.assertRaises(Stopped):
            plan(
                "Build a disc 50 mm in diameter and 5 mm thick. Add a pad 36 x 36 x 3 mm at the center."
            )
        with self.assertRaises(Stopped):
            Layout("polar", count=3, radius=0.001).points()
