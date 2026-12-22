# Direct REST benchmark

Install the cloud and mac extras. Use a clean checkout and the same signed-in
GitHub Desktop setup as in [the Agent guide](agent.md). Review the files and
destination before calling this Python API. It publishes a branch and opens a
real pull request. It cannot merge. Use a temporary token limited to this
repository with pull request read and write access. GitHub Desktop handles Git.

~~~python
from getpass import getpass
from pathlib import Path
from reflexlab.agent import Request, safe_files
from reflexlab.direct_pr import benchmark

request = Request("OWNER/REPO", "main", "feature/example", "Example", "Reviewed change")
files = safe_files(Path("../reviewed").resolve(), ["docs/example.md"])
result = benchmark(Path.cwd(), request, files, input("GitHub noreply identity: "),
                   Path("../direct-example.json"), getpass("GitHub token: "))
~~~

The preflight checks for an existing PR and warms a single HTTPS client.
The POST is sent once. A background GET overlaps local response validation.
Both checks must succeed. Inspect created_number and the remote state before
recovering from any failure. The HTTP records indicate observed stream reuse.
No request headers or bodies are logged.

See [timing definitions](agent-timing.md). The direct POST duration replaces
the bridge create call. Remote PR time includes both POST and readback.
workflow_ms starts after preflight. total_ms also includes client setup,
planning and preflight, excluding credential entry and final summary export.
Agent model counts cover only the fixed local planner and execution.
