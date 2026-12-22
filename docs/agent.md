# ReflexLab Agent — open a pull request

This first agent runs one bounded workflow. A planner may propose a sequence, but the executor accepts only branch → commit → push → open PR. There is no merge action. The default rule planner needs no API key. Alternative planners implement the Python `Planner` protocol and cannot supply commands, file content or destinations.

## Before running

Use a disposable, clean checkout with a current `origin/main`, a new branch, Git and an authenticated GitHub CLI. Review every new file, PR description and title. Only new Markdown and Python files under the specified source directory are accepted. The pattern scan is a guardrail, not a complete secret detector. This command **publishes** code and opens a real PR. It never forces a push or deletes a branch.

Install ReflexLab into a separate environment. From the target checkout, with a reviewed file in a sibling folder, run the following after substituting your repository and GitHub noreply identity.

~~~sh
git fetch origin main:refs/remotes/origin/main
python -m reflexlab.agent --execute \
  --repo OWNER/REPOSITORY --head feature/agent-demo \
  --identity YOUR_GITHUB_NOREPLY_ADDRESS \
  --title "Add agent example" --body "Small reviewed example for the PR benchmark." \
  --source ../reviewed --report ../reports/agent-demo.json docs/example.md
~~~

On macOS, `--desktop` selects an Accessibility adapter for the push. Open the exact checkout in English GitHub Desktop, sign in and grant Accessibility to the launcher. The adapter waits for the repository name and branch, activates the publish button and verifies the remote commit through Git. Use a unique repository name and keep other Desktop windows closed. A private remote also requires Git read credentials. Without this flag Git pushes directly.

The optional `--bridge` mode emits one line beginning with `REFLEXLAB_PR ` and a JSON request. A trusted host can use an existing GitHub connection to open and read back the PR, then send one JSON line on stdin with number, url, head, base, head_sha, base_sha, state and merged. The host must verify the destination, use a timeout and reject duplicate requests. The default transport uses GitHub CLI.

## Measurement

Run `python -m unittest discover -s tests` for offline checks without a push. Live reports measure four actions, including verification, file staging, window activation, network and bridge waits. Preflight, planning and report writes are excluded. With four samples, nearest-rank P95 is the maximum. A stopped workflow retains its completed and failed attempts. Investigate partial state before retrying. One successful workflow cannot establish a general success rate. Human review is the final checkpoint.
