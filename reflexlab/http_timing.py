"""HTTPX request hook recording durations without URLs, headers or bodies."""
from .models import now


def timing_hook(rows):
    def on_request(request):
        stamps = {}
        start = now()
        row = dict(method=request.method, start_ms=start)
        rows.append(row)

        def trace(event, info):
            name = event.split(".", 1)[-1]
            tick = now()
            stamps[name] = tick
            if name == "send_request_headers.started":
                row["setup_ms"] = tick - start
            for phase, key in (("connect_tcp", "tcp_ms"), ("start_tls", "tls_ms")):
                if name == phase + ".complete" and phase + ".started" in stamps:
                    row[key] = tick - stamps[phase + ".started"]
            if name == "receive_response_headers.complete":
                sent = stamps.get("send_request_body.complete")
                if sent is not None:
                    row["headers_wait_ms"] = tick - sent
            if name == "receive_response_body.complete":
                row["total_ms"] = tick - start
                if "send_request_headers.started" in stamps:
                    row["exchange_ms"] = tick - stamps["send_request_headers.started"]

        request.extensions["trace"] = trace
    return on_request
