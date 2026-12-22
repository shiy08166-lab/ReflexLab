# Git Database benchmark

Follow [the direct setup](direct-pr.md) with a clean public checkout and
current origin/main. Grant the temporary repository token Contents and Pull
requests read/write permissions. Use the same reviewed Request, safe_files
mapping and noreply identity. Import benchmark from reflexlab.git_database
in place of reflexlab.direct_pr and choose a new report path.

This runs a real publication. Preflight reads Git refs and checks for an
existing PR in parallel. The worker creates a remote branch at main, creates
a tree with inline file contents and a commit, advances the branch without
force and checks the remote SHA. It then opens and verifies a PR. No Desktop
or local branch changes are required. There is no merge action.

The commit response includes both tree and commit calls. Push measures the
ref update, followed by a separate verification GET. PR creation overlaps
with its full step time. Do not sum overlapping durations. Total time starts
after credential entry and includes worker setup and preflight. No writes
are replayed. Check for partial remote state before recovering a failed run.
