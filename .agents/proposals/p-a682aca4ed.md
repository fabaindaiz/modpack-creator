---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-a682aca4ed
bundle: agent-guides
carrier: r-7985ee
base: 0.0.43
digest: 6a21de0143e9
kind: knowledge
action: new
target: a-new-enum-over-a-stored-field-reads-old-documents
lacks: a second occurrence
seen: "2026-12-08"
---

# Proposal: a-new-enum-over-a-stored-field-reads-old-documents

Turning a stored free-text field into a closed enumeration needs a test that reads a document written before the change: the value the code no longer writes is still in the store, and a reader validating against the new enumeration refuses it, so the record disappears from lists or fails to load. The enumeration has to keep the old values readable (as members, or mapped on read), and the test has to load an old document from the store, not build a new one in memory.

## Evidence

In one carrier a field of a stored record became an enumeration so that the published schema could list its values; a fresh-context review found that records already stored with an older value no longer loaded. Fixed with the old value accepted on read and a test that stores the old document first. Seen once, here; thin. Literature: Kleppmann, Designing Data-Intensive Applications (2017), chapter 4, on backward compatibility: new code must read data written by old code.
