import tempfile
import unittest
from pathlib import Path
from reflexlab.models import Stopped
from reflexlab.trials import check_worktrees


class IsolationTests(unittest.TestCase):
    def test_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(Stopped, "Duplicate"):
                check_worktrees([d, Path(d) / "."], "base", [])

    def test_empty_batch(self):
        with self.assertRaises(Stopped):
            check_worktrees([], "base", [])
