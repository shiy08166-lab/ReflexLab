import csv
import unittest

from scripts.summarize_drag import CLIENTS, COLUMNS, DEFAULT, summarize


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
    def test_two_clients_require_explicit_scope_and_complete_pairs(self):
        pair = [r for r in rows() if r["client"] != "sky"]
        for i, row in enumerate(pair, 1):
            row["order"] = str(i)
        with self.assertRaises(ValueError):
            summarize(pair)
        with self.assertRaises(ValueError):
            summarize(rows(), reflexlab_only=True)
        with self.assertRaises(ValueError):
            summarize(pair[:-1], reflexlab_only=True)
        pair[-1].update(outcome="paused", total_ms="")
        data = summarize(pair, reflexlab_only=True)
        self.assertEqual(set(data["clients"]), {"swift", "codex"})
        self.assertEqual(data["attempts"], 4)
        self.assertEqual(data["matched_groups"], 1)
        self.assertEqual(data["clients"]["codex"]["verified"], 1)
        self.assertEqual(data["clients"]["swift"]["matched"]["task"]["n"], 1)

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

    def test_median_uses_complete_tasks_and_separates_matched_groups(self):
        trials = rows()
        trials[3].update(step3_ms="18", total_ms="30", observed_ms="30")
        trials[5].update(outcome="timeout", total_ms="", observed_ms="75000")
        data = summarize(trials)["clients"]
        self.assertEqual(data["swift"]["all_verified"]["task"]["median_ms"], 25)
        self.assertEqual(data["swift"]["matched"]["task"]["median_ms"], 20)
        self.assertEqual(data["sky"]["all_verified"]["task"]["median_ms"], 20)

    def test_full_step_p95_uses_rank_29_of_30(self):
        trials = rows() * 5
        trials = [
            dict(r, order=str(i + 1), group=str(i // 3)) for i, r in enumerate(trials)
        ]
        for i, value in enumerate((10, 25, 100)):
            total = str(12 + value)
            trials[3 * i].update(step3_ms=str(value), total_ms=total, observed_ms=total)
        timing = summarize(trials)["clients"]["swift"]["all_verified"]
        self.assertEqual(timing["full_step"]["n"], 30)
        self.assertEqual(timing["full_step"]["p95_ms"], 25)
        self.assertEqual(timing["task"]["median_ms"], 20)

    def test_first_attempt_dataset(self):
        with DEFAULT.open(newline="", encoding="utf-8") as file:
            data = summarize(csv.DictReader(file))
        self.assertEqual(data["attempts"], 9)
        self.assertEqual(data["matched_groups"], 0)
        for name, client in data["clients"].items():
            self.assertEqual(client["attempts"], 3)
            self.assertEqual(client["verified"], int(name == "sky"))
            self.assertEqual(client["matched"]["task"]["n"], 0)
            self.assertIsNone(client["matched"]["full_step"]["mean_ms"])
            self.assertIsNone(client["matched"]["task"]["median_ms"])
            if name != "sky":
                self.assertIsNone(client["all_verified"]["full_step"]["p95_ms"])
        sky = data["clients"]["sky"]["all_verified"]
        self.assertEqual(sky["full_step"], dict(n=3, mean_ms=4767.2, p95_ms=6317.408))
        self.assertEqual(sky["task"]["mean_ms"], 14301.6)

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
