# GraphQL publication experiment

Follow the [watcher setup](ci-watch.md) in a disposable checkout, importing
publish_and_wait from reflexlab.graphql_publish. GitHub attributes the remote
commit to the authenticated account. Review profile and email visibility
before explicitly passing accept_attribution=True. The local identity only
applies to the local commit.

A REST call creates the remote branch at the checked base. One GraphQL
createCommitOnBranch mutation writes all reviewed additions with an expected
head. The local and remote commit IDs can differ. The agent verifies the
tree and parent, reads the remote ref and checks the PR against the remote
ID. Check partial state after failure. No merge or write retry is performed.

The publication HTTP trace excludes Git subprocesses and CI polling.
connect_ms covers TCP setup including name resolution. tls_ms covers the
handshake. Reused connections omit setup fields. exchange_ms covers request
headers through the full response. response_headers_wait_ms covers the end
of request upload through receipt of response headers. It includes transport
and server work. Server-only processing time is unknown. These overlapping
durations must not be added together.
