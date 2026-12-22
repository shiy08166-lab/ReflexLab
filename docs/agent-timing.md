# Measuring the Desktop workflow

Follow [agent.md](agent.md) with Desktop and bridge mode. In a Python runner,
construct TimedActions from reflexlab.agent_timing in place of PullRequestActions.
Call run_agent and pass the resulting steps to phases. The bridge must add
create_call_ms and read_call_ms to the PR reply by timing the create request
and the independent readback on the host.

- Decision measures local rule evaluation and completed-prefix validation per
  step. Initial planning and preflight are separate. No LLM runs.
- Response includes local verification for branch and commit, and time to
  Accessibility acceptance for push. For PR creation the first observable
  acknowledgement is the create API result, measured by the host. This excludes
  host scheduling and subsequent readback.
- Remote completion measures time after push acceptance until the remote SHA
  matches, and the full PR bridge round trip through independent verification.
  These measurements include network and polling. PR response overlaps remote
  completion. Do not add the metrics. Local steps have no remote sample.

Report first-pass workflow success separately from latency. Inspect raw failures
and polling errors. Nearest-rank P95 is the maximum for this small sample.
