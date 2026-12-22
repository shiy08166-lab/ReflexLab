import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from reflexlab.__main__ import compare, measure, parser, save
from reflexlab.core import Memory, workflow
from reflexlab.metrics import describe
from reflexlab.models import Candidate, Stopped, validate
from reflexlab.providers import Cloud, Qwen
from reflexlab.store import Products, first_product


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.args = parser().parse_args(["bench"])
        self.protocol = dict(version=1, mode="offline", seed=1729)

    def test_no_network(self):
        with patch("socket.socket.connect", side_effect=AssertionError):
            d = workflow(self.args, None)
        self.assertEqual(measure(d, self.protocol)["steps_ok"], 12)
        self.assertEqual(len(d["tasks"]), 4)

    def test_seed(self):
        def labels():
            return [
                s["visible_candidates"] for s in workflow(self.args, None)["stages"]
            ]

        first = labels()
        self.assertEqual(first, labels())
        self.args.seed += 1
        self.assertNotEqual(first, labels())

    def test_paraphrases_keep_misses(self):
        self.args.lexical = True
        d = workflow(self.args, None)
        self.assertTrue(d["completed"])
        self.assertLess(d["metrics"]["task_success_rate"], 1)
        self.assertEqual(d["metrics"]["all_stage_latency"]["n"], len(d["stages"]))

    def test_percentiles(self):
        self.assertEqual(describe(range(1, 61))["p95_ms"], 57)
        self.assertEqual(describe(range(12))["p95_ms"], 11)
        self.assertIsNone(describe([])["mean_ms"])

    def test_reject_unsafe_decisions(self):
        for choice, c in [("C0", 1), ("C1", True), ("C1", 1.1), ("C1", float("nan"))]:
            with self.assertRaises(ValueError):
                validate(
                    dict(id=choice, confidence=c), [Candidate("C1", "Ok")], "test", 0
                )
        m = Memory()
        m.show_choices([], "")
        with self.assertRaises(Stopped):
            m.click_choice("C3")

    def test_comparison(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.json"
            d = dict(protocol=self.protocol, run=workflow(self.args, None))
            save(path, d)
            self.assertEqual(compare([path, path])["delta_ms"]["mean_ms"], 0)
            with self.assertRaises(FileExistsError):
                save(path, d)
            self.protocol["seed"] += 1
            other = path.with_name("other.json")
            save(other, d)
            with self.assertRaises(ValueError):
                compare([path, other])
            self.protocol["seed"] -= 1
            d["run"]["tasks"][0]["success"] = False
            failed = path.with_name("failed.json")
            save(failed, d)
            with self.assertRaises(ValueError):
                compare([path, failed])

    def test_fragmented_response(self):
        parser = Products()
        for text in ['<a href="/product/ind', 'ex/123"><h3>Test &amp; ', "Co</h3></a>"]:
            parser.feed(text)
        self.assertEqual(parser.rows[0]["title"], "Test & Co")
        with self.assertRaises(ValueError):
            first_product(
                '<a href="https://example.org/product/index/123"><h3>X</h3></a>'
            )

    def test_missing_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(Stopped):
                Cloud(Mock())

    def test_cloud_contract(self):
        client = Mock()
        with patch.dict(
            os.environ, DEEPSEEK_API_KEY="dummy-planner", QWEN_API_KEY="dummy-decider"
        ):
            c = Cloud(client)
            client.post.return_value.json.return_value = {
                "choices": [{"message": {"content": '["Select red"]'}}]
            }
            self.assertEqual(c.plan("Choose red", 1)[0], ["Select red"])
            client.post.return_value.json.return_value = {
                "answers": {"button": {"choice": "C1", "confidence": 0.9}}
            }
            self.assertEqual(Qwen(c).choose("red", [Candidate("C1", "Red")]).id, "C1")
            with tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(Stopped):
                    save(Path(folder) / "sample.json", dict(value=c.keys["qwen"]))
            self.assertEqual(c.counts, {"deepseek": 1, "qwen": 1})


if __name__ == "__main__":
    unittest.main()
