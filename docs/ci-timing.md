# Reading a publication and CI report

Use [the watcher](ci-watch.md) once per trial. Keep the same head commit
through verification. A push run or a previous attempt cannot substitute
for the current pull request run.

- Pool the four decision and response samples separately. With four samples
  the nearest-rank P95 is the largest observation.
- Use total_ms for setup, preflight and publication. The four step durations
  are already part of that number.
- Use ci.wait_ms for observed waiting, including polling and final readback.
  This can exceed the interval between GitHub run timestamps.
- Use end_to_end_ms for the combined duration and end_to_end_ok for success.
  A successful publication alone does not establish a successful CI run.
