from types import SimpleNamespace
import unittest
from unittest.mock import patch

from reflexlab.http_timing import timing_hook


class TimingTests(unittest.TestCase):
    def test_tunnel_then_request(self):
        request = SimpleNamespace(method="POST", extensions={})
        rows = []
        with patch("reflexlab.http_timing.now", side_effect=range(10)):
            timing_hook(rows)(request)
            trace = request.extensions["trace"]
            for event in ("send_request_headers.started", "start_tls.started",
                          "start_tls.complete", "send_request_headers.started",
                          "send_request_body.complete", "receive_response_headers.complete",
                          "receive_response_body.complete"):
                trace("http11." + event, {})
        self.assertEqual(rows[0]["exchange_ms"], 3)
        self.assertEqual(rows[0]["setup_ms"], 4)
        self.assertEqual(rows[0]["headers_wait_ms"], 1)
