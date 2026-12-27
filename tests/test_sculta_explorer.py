"""Keep the downloadable report in sync with the two public runs."""

import csv
from hashlib import sha256
import json
import re
import unittest

from scripts.build_sculta_explorer import END, PAGE, RUNS, START, refresh, unpack
from scripts.sculta_composition import TASKS
from scripts.sculta_tasks import triangles


class ExplorerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")
        cls.data = json.loads(cls.html.split(START)[1].split(END)[0])

    def test_matches_public_inputs_without_local_artifacts(self):
        self.assertEqual(self.html, refresh(self.html))
        self.assertEqual(list(self.data), ["runs", "models"])
        self.assertEqual(tuple(self.data["runs"]), RUNS)
        self.assertEqual(list(self.data["models"]), [task.name for task in TASKS])
        for task in TASKS:
            model = self.data["models"][task.name]
            self.assertEqual(model["prompt"], task.prompt)
            self.assertEqual(set(model), {"prompt", "geometry"})
            self.assertEqual(set(model["geometry"]), {"xyz", "faces"})
            mesh = unpack(model["geometry"])
            self.assertTrue(triangles(mesh))
            for run in RUNS:
                csv_text = self.data["runs"][run]
                path = PAGE.parent / "data" / f"{run}.csv"
                self.assertEqual(csv_text, path.read_text(encoding="utf-8"))
                pair = [
                    r
                    for r in csv.DictReader(csv_text.splitlines())
                    if r["task"] == task.name
                ]
                self.assertEqual({r["client"] for r in pair}, {"skydive", "reflexlab"})
                self.assertEqual(
                    [r["stl_sha256"] for r in pair], [sha256(mesh).hexdigest()] * 2
                )

    def test_rejects_changed_geometry(self):
        mesh = self.data["models"]["rail"]["geometry"]
        start = mesh["xyz"][0]
        altered = ("B" if start[0] == "A" else "A") + start[1:]
        changed = self.html.replace(start, altered, 1)
        with self.assertRaisesRegex(ValueError, "Unverified geometry"):
            refresh(changed)

    def test_single_file_and_readme_preview(self):
        self.assertIn("default-src 'none'", self.html)
        self.assertNotRegex(self.html, r'(?i)(?:src|href)\s*=\s*["\x27](?!#)')
        self.assertNotIn("fetch(", self.html)
        self.assertNotIn("XMLHttpRequest", self.html)
        for page in ["benchmark.md", "sculta-local-decisions.md", "../README.md"]:
            self.assertIn(PAGE.name, (PAGE.parent / page).read_text(encoding="utf-8"))
        image = PAGE.parent / "images" / "sculta-explorer.png"
        self.assertEqual(image.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        readme = (PAGE.parents[1] / "README.md").read_text(encoding="utf-8")
        intro = readme.split("\n## ", 1)[0]
        releases = "https://github.com/shiy08166-lab/ReflexLab/releases"
        tag = re.search(re.escape(releases) + r"/tag/v([\w.-]+)\)", intro)
        self.assertIsNotNone(tag, "Missing pre-release link above the first section")
        version = tag.group(1)
        downloads = f"{releases}/download/v{version}"
        demo = f"{downloads}/ReflexLab-{version}-Explorer.html"
        self.assertIn(f"]({downloads}/ReflexLab-{version}-macOS-arm64.dmg)", intro)
        self.assertIn(f"]({downloads}/SHA256SUMS.txt)", intro)
        self.assertIn(f"]({demo})", intro)
        self.assertRegex(intro, rf'<a href="{re.escape(demo)}">\s*<img ')
        self.assertIn(f"](docs/images/{image.name})]({demo})", readme)
        self.assertIn(f"](docs/{PAGE.name})", readme)
