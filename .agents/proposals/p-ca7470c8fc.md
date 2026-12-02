---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-ca7470c8fc
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: knowledge
action: extends
target: ratchet-in-a-pinned-environment
lacks: sweep runs after the fix showing it holds; a second carrier
seen: "2026-12-01"
---

# Proposal: ratchet-in-a-pinned-environment

A new boundary for ratchets on rendered measurements: when the measured value depends on time inside the subject itself (a layout shift that depends on when rows arrive by polling, a page whose content changes with a background worker), the variance is not the machine's and cannot be pinned by pinning the toolchain; a single run is enough to lower a baseline into noise, and a later run goes red with no change. Freezing the subject's inputs for the measurement (fixed data, the background work off while measuring, one clock shared by the seed and the browser, polling held) removed it, where a margin or repeated runs would only have widened the band. The note's "relative within one run" and "interval" remedies fit machine variance; for variance the subject produces, determinism of the inputs comes first.

## Evidence

One carrier, one owner, 2026-12-01..02. A delegate lowered several baselines of a visual sweep from one run; one of them, a layout-shift figure, was bimodal (two modes about 1.6 times apart between runs) and the jobs page changed with the rows a poll delivered. The baselines were restored to the main branch's values, and no sweep of that session came out clean. Offered three fixes (fixed data with polling held; a margin on those measures; two runs), the owner took fixed data; the change landed as a commit that measures with the worker off, one clock for the seed and the browser, polling held in the affected contexts, and each layout shift recorded with what moved. A fixed one-page probe was added beside the sweep for re-measuring one value. The same class at unit-test scale, in the same period: a role test failed only in some orders because a fake injected by one test leaked into the next; it passed alone and in the suite's normal order, so a re-run would have hidden it, and it went to the roadmap as hidden state to remove rather than as a flaky test to retry. Three log entries mention an intermittent test. Literature: not consulted in this run.
