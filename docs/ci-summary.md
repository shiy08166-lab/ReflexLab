# Summarize CI trials

After [isolated trials](isolated-trials.md) using the [CI watcher](ci-watch.md),
run this offline command once on the individual reports.

~~~sh
python -m reflexlab.ci_summary ../reports/round-*.json
~~~

Count every attempted trial once. Only end_to_end_ok counts as success.
A stop before publication contributes its elapsed duration but no CI wait.
Inspect sample counts when comparing partial runs. Decision and response
metrics pool individual steps. CI wait and end-to-end metrics use trial
durations. For ten samples nearest-rank P95 equals the maximum.
