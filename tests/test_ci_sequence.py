import unittest
from pathlib import Path
from unittest.mock import patch

from reflexlab.ci_watch import publish_and_wait


class SequenceTests(unittest.TestCase):
    @patch("reflexlab.ci_watch.watch")
    @patch("reflexlab.ci_watch.benchmark")
    def test_failed_publication_does_not_poll(self, publish, watch):
        publish.return_value = {"workflow_ok": False}
        result = publish_and_wait(Path.cwd(), None, {}, "", Path("unused"), "")
        self.assertFalse(result["workflow_ok"])
        watch.assert_not_called()
