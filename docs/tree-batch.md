# Single tree request

Follow [the hybrid setup](hybrid.md), importing benchmark from
reflexlab.tree_batch and using a new report path. Only supply reviewed
UTF-8 additions. Content is uploaded as soon as local commit begins, so an
unsuccessful local commit can leave an unreferenced tree on GitHub.

One tree POST contains all files inline. The commit timer covers dispatch
and local Git work. Publication waits for any remaining tree work and checks
the tree and commit IDs before creating the remote branch. Readback must
succeed before PR creation. The overlap metric measures concurrent client
work and is already included in elapsed time.
