# Session worker for native Git and REST

Follow [the direct API setup](direct-pr.md). Use a trusted clean checkout,
configured Git push credentials and a GitHub token for pull requests. Desktop
is unnecessary. Replace the benchmark call with the following code after
reviewing the destination and new files. This publishes a branch and a PR.

~~~python
from reflexlab.resident import Resident

worker = Resident(getpass("GitHub token: "))
try:
    job = worker.submit(Path.cwd(), request, files, input("GitHub noreply identity: "),
                        Path("../resident-example.json"))
    result = job.result()
finally:
    worker.close()
~~~

Reuse one worker for sequential reviewed jobs during a session. Close it when
finished. No background service is installed. A fresh ref snapshot overlaps
the open-PR query. After native push the worker reads the remote SHA again.
Only verified steps advance. Check partial state before any retry.

The job timer starts at submission. Workflow time excludes preflight. Unlike
Desktop menu acceptance, native Git response includes waiting for push to exit.
Remote push verification is additional. REST create time is included in full PR
time. Do not sum overlapping metrics or treat a queued job as successful.
