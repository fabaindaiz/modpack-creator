---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-e583ef60da
bundle: agent-guides
carrier: r-7985ee
base: 0.0.43
digest: 6a21de0143e9
kind: knowledge
action: new
target: zsh-does-not-split-unquoted-variables
lacks: "refused: the bundle's shell check already detects it"
seen: "2026-12-08"
---

# Proposal: zsh-does-not-split-unquoted-variables

Under zsh, a variable holding words with spaces and expanded unquoted is not split into words as bash would split it, so a loop written for bash passes one argument where it meant several.

## Evidence

In one carrier a loop over a variable of branch names passed the whole string as one argument under the login shell; it was rerun under bash. Refused because the bundle's shell check already detects this pattern.
