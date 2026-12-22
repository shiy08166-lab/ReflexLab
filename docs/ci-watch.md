# Wait for ReflexLab CI

Use the [tree batch setup](tree-batch.md) and import publish_and_wait from
reflexlab.ci_watch in place of benchmark. This creates a real PR. The watcher
uses the publication token to read GitHub Actions metadata every five seconds for up to ten minutes.
It checks the branch, head SHA, pull request event, workflow and four required
jobs, then reads the PR again. It never merges. Keep REQUIRED synchronized
with the workflow and branch protection settings.

The original phases cover four publication steps. total_ms ends after
publication. ci.wait_ms includes polling, API delays and final verification.
end_to_end_ms combines those durations. Check end_to_end_ok for CI success.
For standalone monitoring, pass token as a keyword argument to watch.
Anonymous requests may hit shared rate limits. An unavailable or timed-out watcher does not imply a failed GitHub job.
