---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-9d70af53ce
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: method
action: new
target: a-write-deny-on-tracked-paths-breaks-tree-changing-git
lacks: a carrier under a second owner; the host's sandbox documentation
seen: "2026-10-30"
---

# Proposal: a-write-deny-on-tracked-paths-breaks-tree-changing-git

A sandbox that denies writes to paths the repository tracks (the agent's own configuration, its installed skills, the vendored bundle) breaks every git command that rewrites the working tree across those paths: a checkout, a merge or a hard reset between commits that differ there starts writing, is refused partway, and leaves the tree half-changed. The deny exists for a good reason, so the work-arounds are plumbing that never touches the tree (a fast-forward by `fetch . a:b`, a commit built on a separate index with `commit-tree` and `update-ref`) or a step handed to the human outside the sandbox. A bundle update is the case that always hits it, since it rewrites exactly the protected paths, so a plan that merges an update names who runs the merge before it starts.

## Evidence

One carrier, one owner, three incidents across two months, the last two in this period: a branch switch between branches that differed in the bundle failed halfway (about ninety files left half-written, restored by the human); a later close could not check out the main branch because it rewrote the bundle, and built its commits without checkout instead; on 2026-12-02 a merge of the main branch into a feature branch was refused because it wrote the bundle's method files and the installed skills. The carrier's roadmap counts the class as one friction with its work-arounds. Overlaps the earlier proposal on steps a permission layer can read, which covered handing such a step to the human; this one is the cause and the plumbing that avoids it. Literature: not consulted in this run.
