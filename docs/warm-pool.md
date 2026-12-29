# Warm HTTPS pool experiment

Follow the [CI watcher guide](ci-watch.md), importing publish_and_wait from
reflexlab.warm_pool. Optionally pass a trusted local HTTP proxy via the proxy
keyword. Configure Git separately. This creates a real PR and never merges it.

One HTTPX client warms the GitHub API connection with a read-only rate limit
query. The same pool is used for publication and CI, with a 120 second idle
expiry. A peer may still close the connection. The pool closes after the trial.
Git reference discovery runs in a separate process.

Warm-up is included in total_ms and end_to_end_ms. CI polling starts after
publication and includes final PR verification. The four action timers do
not include preflight or CI. Compare publication requests separately from
warm-up and polling. Connection setup and request exchange are distinct.
