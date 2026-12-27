import itertools
import unittest

from reflexlab.drag import check_names, drag_plan
from scripts.drag_challenge import cases
from scripts.ordered_drag import OrderedDrag


class DragChallenge(unittest.TestCase):
    def test_rotation_and_instructions(self):
        groups = list(cases())
        self.assertEqual(len(groups), 3)
        for position in range(3):
            self.assertEqual(
                {c["clients"][position] for c in groups}, {"sky", "swift", "codex"}
            )
        for c in groups:
            prepared = c["prepare"][2:]
            check_names(prepared)
            self.assertCountEqual(prepared, c["order"])
            self.assertNotEqual(prepared, c["order"])
            self.assertEqual(drag_plan(c["prompt"])["files"], c["order"])

    def test_every_order_and_repetition(self):
        for case in cases():
            paths = ["/fixture/" + name for name in case["order"]]
            for sequence in itertools.product(paths, repeat=3):
                with self.subTest(case=case["group"], sequence=sequence):
                    doc = "Drop list" + "".join(sequence) + "\n"
                    actual = OrderedDrag(paths).observe(doc, 1)
                    self.assertEqual(actual, list(sequence) == paths)

    def test_corrections_and_wrong_parent_directory(self):
        for case in cases():
            paths = ["/fixture/" + name for name in case["order"]]
            a, b, c = paths
            observer = OrderedDrag(paths)
            self.assertFalse(
                observer.observe(a.replace("/fixture/", "/other/") + b + c, 1)
            )
            self.assertFalse(observer.observe(a + c, 2_000_000))
            self.assertFalse(observer.observe(a + b, 5_000_000))
            self.assertTrue(observer.observe(a + b + c, 9_000_000))
            self.assertEqual([e["step_ms"] for e in observer.events()], [2, 3, 4])
