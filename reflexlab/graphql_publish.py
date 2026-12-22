"""Experimental publication with GitHub-managed commit attribution."""
import base64
import json

from .agent import require
from .agent_timing import TimedActions
from .ci_watch import watch
from .git_database import DatabaseActions
from .models import now
from .resident import Resident

MUTATION = """
mutation Publish($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) {
    commit { oid tree { oid } parents(first: 2) { nodes { oid } } }
  }
}
"""


def build_input(req, base, files):
    additions = [dict(path=name, contents=base64.b64encode(data).decode("ascii"))
                 for name, data in sorted(files.items())]
    return dict(branch=dict(repositoryNameWithOwner=req.repo, branchName=req.head),
                expectedHeadOid=base, message=dict(headline=req.title),
                fileChanges=dict(additions=additions))


def checked_oid(payload, tree, base):
    require(not payload.get("errors"), "GraphQL returned errors")
    commit = payload["data"]["createCommitOnBranch"]["commit"]
    require(commit["tree"]["oid"] == tree and
            commit["parents"]["nodes"] == [{"oid": base}], "Remote content mismatch")
    return commit["oid"]


def instrument(rows):
    def on_request(request):
        start = now()
        stamps = {}
        row = dict(method=request.method, path=request.url.path, server_processing_ms=None)
        rows.append(row)

        def trace(event, info):
            tick = now()
            name = event.split(".", 1)[-1]
            stamps[name] = tick
            for key, label in (("connect_tcp", "connect_ms"), ("start_tls", "tls_ms")):
                if name == key + ".complete" and key + ".started" in stamps:
                    row[label] = tick - stamps[key + ".started"]
            if name == "receive_response_headers.complete":
                sent = stamps.get("send_request_body.complete")
                if sent is not None:
                    row["response_headers_wait_ms"] = tick - sent
            if name == "receive_response_body.complete":
                row["request_total_ms"] = tick - start
                if "send_request_headers.started" in stamps:
                    row["exchange_ms"] = tick - stamps["send_request_headers.started"]

        request.extensions["trace"] = trace
    return on_request


class GraphQLActions(DatabaseActions):
    branch = TimedActions.branch
    commit = TimedActions.commit

    def advance(self, e):
        require(self.git("rev-parse", "HEAD") == self.revision
                and self.git("branch", "--show-current") == self.req.head, "Head changed")
        tree = self.git("rev-parse", "HEAD^{tree}")
        e.update(local_sha=self.revision, tree=tree)
        self.create_branch(e)
        start = now()
        response = self.client.post(
            "https://api.github.com/graphql",
            json=dict(query=MUTATION, variables=dict(
                input=build_input(self.req, self.base, self.files))),
            follow_redirects=False,
        )
        e.update(graphql_ms=now()-start, status=response.status_code)
        response.raise_for_status()
        self.revision = checked_oid(response.json(), tree, self.base)
        verify = now()
        self.verify_ref(self.db("GET", "ref/heads/" + self.req.head), self.revision)
        e.update(verified_sha=self.revision, remote_verify_ms=now()-verify)


def publish_and_wait(root, request, files, identity, report, token, *, accept_attribution=False):
    require(accept_attribution, "Review GitHub account attribution before publishing")
    start = now()
    rows = []
    worker = Resident(token)
    worker.client.event_hooks["request"].append(instrument(rows))
    try:
        result = worker.submit(root, request, files, identity, report,
                               adapter=GraphQLActions).result()
    finally:
        worker.close()
    result.update(total_ms=now()-start, first_pass=result["workflow_ok"], network=rows,
                  timing_notes="Publish includes remote branch creation and mutation. "
                  "Ref readback follows. HTTP trace covers publication client only. "
                  "Header wait includes network time. Backend duration is unavailable.")
    report.write_text(json.dumps(result, indent=2))
    if result["workflow_ok"]:
        return watch(request.repo, result, report, token=token)
    return result
