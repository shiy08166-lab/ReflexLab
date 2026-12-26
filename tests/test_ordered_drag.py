import unittest

from scripts.ordered_drag import OrderedDrag


class OrderedDragTests(unittest.TestCase):
    def setUp(self):
        self.paths = [f"/fixture/{name}.txt" for name in ("Ocean", "Pine", "Coral")]
        self.tracker = OrderedDrag(self.paths)

    def test_heading_and_layout_are_optional(self):
        joined = "".join(self.paths)
        for text in (
            joined,
            "Drop list\n" + joined,
            "Drop list" + joined + "\n",
            "\n".join(self.paths),
            ", ".join(self.paths),
            "\n".join(f"file://{p}" for p in self.paths),
        ):
            self.assertTrue(OrderedDrag(self.paths).observe(text, 1))

    def test_inexact_duplicates_and_misordered_are_rejected(self):
        a, b, c = self.paths
        for text in (
            a + b,
            a + b + c + a,
            b + a + c,
            a + b + b,
            a + b + c + ".bak",
            "/other" + a + b + c,
            a + b + c + "/extra",
            "Ocean.txt" + b + c,
            "Drop lis" + a + "t\n" + b + c,
        ):
            self.assertFalse(OrderedDrag(self.paths).observe(text, 1))

    def test_correction_uses_the_same_clock(self):
        a, b, c = self.paths
        tracker = self.tracker
        self.assertFalse(tracker.observe("Drop lis" + a + "t\n", 1_000_000))
        self.assertFalse(tracker.observe(a, 4_000_000))
        self.assertFalse(tracker.observe(a + c, 6_000_000))
        self.assertFalse(tracker.observe(a + b, 10_000_000))
        self.assertTrue(tracker.observe(a + b + c, 13_000_000))
        self.assertEqual([e["step_ms"] for e in tracker.events()], [4, 6, 3])

    def test_undo_removes_provisional_steps(self):
        a, b, c = self.paths
        for t, v in enumerate((a, a + b, b, a, a + b, a + b + c), 1):
            self.tracker.observe(v, t * 1_000_000)
        self.assertEqual([e["step_ms"] for e in self.tracker.events()], [4, 1, 1])
        with self.assertRaises(ValueError):
            self.tracker.observe("", 1)

    def test_grouped_drop_counts_without_inventing_step_splits(self):
        self.assertTrue(self.tracker.observe("".join(self.paths), 8_000_000))
        observed = self.tracker.events()
        self.assertEqual([e["step_ms"] for e in observed], [None, None, None])
        self.assertEqual(observed[-1]["elapsed_ms"], 8)
