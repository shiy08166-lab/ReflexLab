# Isolated stability trials

Use a separate detached worktree at the same origin/main commit for every
[tree benchmark](tree-batch.md) trial. A previous trial leaves committed files
in its checkout. Reusing that directory violates the new-file requirement.

Before starting the batch, call check_worktrees from reflexlab.trials with the
worktree paths, full base SHA and the reviewed file mapping. Assign a unique
branch and output path to each trial. Keep preflight failures in the denominator.
Use the [summary tool](stability.md) on the raw reports. No automatic merges.
