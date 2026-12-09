---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-efe051e0a5
bundle: agent-guides
carrier: r-7985ee
base: 0.0.44
digest: 4bed11f15036
kind: method
action: new
target: close
topic: machine-register-placement
lacks: nothing
seen: "2026-12-09"
---

# Proposal: close

The machine register command must not create a new top-level folder in a carrier that keeps no register: it says where a register would go and asks, or writes only where the carrier declares one. A carrier's layout is its owner's, and a register written into a private carrier also lists the ids of the other carriers that machine holds, which that carrier's readers have no use for. The close procedure, which asks for the register "where the repository keeps one", should check that condition before calling the command.

## Evidence

During a close, `machine --write --waits ...` in a carrier with no register created `meta/tracking/machines.md`, a new top-level folder, listing nineteen carrier ids and their versions. Nothing in the carrier asked for it; the agent noticed it as untracked work it had not meant to create and removed it, and the wait it recorded was already in the carrier's roadmap hand-off.
