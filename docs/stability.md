# Comparing repeated publication runs

Run the [single tree benchmark](tree-batch.md) with the same reviewed files
and base commit, choosing a new branch and report for every trial. Every live
trial publishes a real branch and opens a PR. Keep the reports outside Git.
Do not merge duplicate changes.

Summarize the individual JSON files locally with the following command.

~~~sh
python -m reflexlab.stability ../reports/round-*.json
~~~

Use each raw report exactly once. Do not include the summary itself.
Decision and response metrics pool the observed step samples across runs.
Missing responses do not count as zero. Inspect the sample counts and failure
records alongside the success rate. Total duration uses one sample per run.
The nearest-rank P95 of ten total durations equals the longest duration.
