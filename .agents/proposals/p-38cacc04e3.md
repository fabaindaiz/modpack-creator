---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-38cacc04e3
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: method
action: new
target: red-check-collects-only-class-methods
lacks: a second carrier with function-style tests
seen: "2026-12-02"
---

# Proposal: red-check-collects-only-class-methods

The red check collects a commit's tests only as methods inside classes, which is what unittest runs, so in a repository whose tests are module-level functions (the default pytest style) it finds no new or changed test in any fix commit and judges each one "adds or changes no test": a constant red that says nothing about the commit, which leaves the carrier the choice of a `Red: none` line on every fix or no red check at all. Collecting module-level `test*` functions as `module.function` ids, run by the carrier's declared runner, would let such a repository use it.

## Evidence

One carrier, one owner. Its tests are pytest functions throughout; it adopted the release without the red-check table and recorded the reason in its adaptations (2026-12-02). Read in the tool: the collector walks the module body and descends only into class definitions; the verdict for a fix with no collected test is a fail. The rule that a test is seen failing first is kept here by the session instead, which the log shows slipping at least twice in the period (code written before its test was seen red; a baseline written before its test). Literature: pytest's documentation, its section on the conventions for test discovery in the good-practices guide (read 2026-12-02), collects `test`-prefixed functions or methods outside of a class, as well as `test`-prefixed methods inside `Test`-prefixed classes without an `__init__`; so the module-level function is a first-class test in the runner most Python repositories use, and a collector that reads only class methods misses it by construction.
