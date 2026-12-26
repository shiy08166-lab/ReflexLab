import unittest

from scripts.summarize_drag import CLIENTS, COLUMNS, summarize


def rows():
    return [
        dict(
            zip(
                COLUMNS,
                [
                    str(i + 1),
                    str(i // 3),
                    c,
                    "verified",
                    "5",
                    "7",
                    "8",
                    "20",
                    "20",
                    "3",
                ],
            )
        )
        for i, c in enumerate(CLIENTS * 2)
    ]


class DragSummary(unittest.TestCase):
    def test_failure_excludes_only_corresponding_group(self):
        trials = rows()
        trials[-1].update(
            outcome="timeout",
            step3_ms="",
            observed_ms="75000",
            total_ms="",
            crossings="2",
        )
        data = summarize(trials)
        self.assertEqual(data["matched_groups"], 1)
        self.assertEqual(data["clients"]["sky"]["success_rate"], 0.5)
        self.assertEqual(data["clients"]["swift"]["all_verified"]["full_step"]["n"], 6)
        for client in data["clients"].values():
            self.assertEqual(client["matched"]["full_step"]["p95_ms"], 8)
            self.assertEqual(client["matched"]["task"]["mean_ms"], 20)

    def test_no_complete_group(self):
        trials = rows()[:3]
        trials[0].update(outcome="stopped", total_ms="")
        data = summarize(trials)
        self.assertIsNone(data["clients"]["swift"]["matched"]["task"]["p95_ms"])

    def test_invalid_observations(self):
        for changes in (
            dict(step2_ms=""),
            dict(step3_ms="inf"),
            dict(client="swift"),
            dict(observed_ms="9"),
            dict(total_ms="nan"),
            dict(total_ms="24"),
            dict(order="1"),
        ):
            trials = rows()
            trials[-1].update(changes)
            with self.assertRaises(ValueError):
                summarize(trials)
