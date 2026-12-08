---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-dc1df05ff1
bundle: agent-guides
carrier: r-7985ee
base: 0.0.43
digest: 6a21de0143e9
kind: method
action: extends
target: prompt-context
topic: after-edit-trigger
lacks: nothing
seen: "2026-12-08"
---

# Proposal: prompt-context

The after-edit trigger runs the privacy check on every file an edit touches, and a carrier cannot narrow it: the hooks table of its carrier file only adds checks. In a private repository the privacy check is meant for what leaves it (the bundle folder, a proposal, a brief), while its own documents name versions, counts and ids on purpose. There, every edit of an ordinary document draws dozens of failures, and the warning stops meaning anything. The trigger should run the privacy check only on the paths that leave the repository (the bundle folder and its proposals) when the carrier is private, or let that table turn the check off for other paths, and keep running it everywhere in a public carrier.

## Evidence

When a private carrier was set up at 0.0.43, the trigger was tried on an edit of the repository's roadmap. It reported a private term, two requirement ids, about twenty version pins and a dozen exact counts, all of them legitimate in that document. The carrier left the after-edit command out of its wiring and kept the other four triggers, so it also lost the Markdown lint the same trigger runs. A noisy check that fires on every edit gets ignored or switched off, and switching it off removes the useful checks wired alongside it.
