# Single Git push with pooled REST verification

Follow the [CI watcher setup](ci-watch.md) and import publish_and_wait from
reflexlab.packed. Use a clean trusted checkout with origin/main up to date,
a new branch and configured Git push credentials. The token passed to the
worker is for REST calls. The workflow publishes real changes and opens a PR.

Git sends the commit and its objects in one push invocation. Git can make
multiple network requests. The response timer includes process completion.
A fresh ref read on the preflight HTTP client runs alongside a local HEAD
check. Both must match before PR creation. Inspect partial state on failure.
The watcher checks the same four CI jobs and leaves the PR open for review.

Compare the full publication step as well as response latency. The tree
batch route overlaps file upload with local commit. Here, network writes
start after the local commit has passed verification.
