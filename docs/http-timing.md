# HTTP timing for route comparisons

Attach timing_hook(rows) from reflexlab.http_timing as an HTTPX request
event hook. Use a separate list per trial and a fresh client per route.
The hook records the method and monotonic timings only. Keep reports local.

Setup runs through the start of the final request headers, including any
proxy tunnel. TCP and TLS durations are components of setup. Exchange time
runs from those request headers through the response body. Header wait
includes both transit and server work. These intervals overlap.

Use the same base commit, reviewed files and CI checks for both trials.
Record the Git preflight separately. An explicit proxy can share an egress
with the default route. A probe endpoint does not prove how GitHub traffic
was routed. Do not infer deployment geography from client settings.
