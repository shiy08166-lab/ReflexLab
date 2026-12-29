"""The example in every language must mean the same read-only operation."""

import json
from pathlib import Path
import re
import unittest

from reflexlab.catalog_commands import catalog_plan
from reflexlab.drag import drag_plan
from reflexlab.models import Stopped
from reflexlab.shopping import parse_goal

ROOT = Path(__file__).resolve().parents[1]


def swift_phrases():
    # All five forms are literal strings. Read the shipped samples, not copies.
    source = (ROOT / "desktop/mac/Localization.swift").read_text(encoding="utf-8")
    rows = re.findall(r"static let (\w+) = Phrase\((.*?)\)\n", source, flags=re.S)
    return {name: json.loads("[" + body + "]") for name, body in rows}


class DesktopLanguages(unittest.TestCase):
    def test_language_entries_and_placeholders(self):
        phrases = swift_phrases()
        self.assertIn("languageLabel", phrases)
        for key, texts in phrases.items():
            self.assertEqual(len(texts), 5, key)
            for value in texts:
                self.assertTrue(value.strip(), key)
                self.assertEqual(value.count("{n}"), int(key == "resultNumber"), key)

    def test_panel_examples_have_identical_effects(self):
        phrases = swift_phrases()
        for key in (
            "appleGoal",
            "bookGoal",
            "boardsGoal",
            "partsGoal",
            "authorsGoal",
            "dragGoal",
        ):
            plans = []
            for text in phrases[key]:
                with self.subTest(text=text):
                    if key == "dragGoal":
                        plan = drag_plan(text)
                        self.assertEqual(
                            plan["files"], ["Ocean.txt", "Pine.txt", "Coral.txt"]
                        )
                    else:
                        plan = catalog_plan(text) or parse_goal(
                            text, include_defaults=True
                        )
                    self.assertEqual(plan["count"], 3)
                    self.assertNotIn("defaults", plan)
                    plans.append(plan)
            self.assertEqual(plans, [plans[0]] * 5)

    def test_custom_quoted_labels_are_preserved(self):
        self.assertEqual(
            catalog_plan(
                "En Arduino, busca «micro», filtra por «Kits» y abre «Micro Starter»"
            ),
            catalog_plan(
                "Arduinoで「micro」を検索して、「Kits」で絞り込み、「Micro Starter」を開く"
            ),
        )
        self.assertEqual(
            drag_plan(
                "Arrastra Pine.txt y Ocean.txt desde Finder al final de RL-List en TextEdit."
            )["files"],
            ["Pine.txt", "Ocean.txt"],
        )

    def test_unsupported_actions_and_paths_are_rejected(self):
        for goal in (
            "En Arduino, busca «uno», filtra por «Board» y abre «Arduino Uno» y compra",
            "Arduinoで「uno」を検索し、「Board」で絞り込み、「購入」を開く",
            "En Arduino, busca «uno», filtra por «Board» y abre «https://example.org»",
            "Arduinoで「uno」を検索し、「Board」で絞り込み、「Uno」を開いて送信",
        ):
            with self.subTest(goal=goal), self.assertRaises(Stopped):
                catalog_plan(goal)
        for goal in (
            "Arrastra ../Pine.txt desde Finder al final de RL-List en TextEdit.",
            "FinderからPlan.txt、plan.txtを順番にテキストエディットのRL-Listの末尾にドラッグする。",
            "從 Finder 依序將 File.txt 逐一拖到「文字編輯」的其他文件末尾。",
        ):
            with self.subTest(goal=goal), self.assertRaises(Stopped):
                drag_plan(goal)
