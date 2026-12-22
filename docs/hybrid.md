# Local commits and parallel publication

Follow [the Git Database setup](git-database.md), using benchmark from
reflexlab.hybrid and a new report path. Use a clean disposable checkout,
a single-line title and standard unsigned Git commits. The worker creates
a local branch and commit, then writes real remote objects and opens a PR.

Up to three file uploads run concurrently. Tree, commit and branch creation
depend on the previous result. A mismatched tree or commit stops publication.
The remote branch is created directly at the verified commit. Background
readback overlaps local checks and must finish before advancing.

Publish response includes upload and ref creation. The complete step includes
readback. Total time includes setup and parallel preflight after credential
entry. Inspect local and remote state before recovering from a failed attempt.
