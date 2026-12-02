---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-be017ea94f
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: knowledge
action: extends
target: a-probe-catalogue-is-an-allow-list-not-a-shell
lacks: a second carrier
seen: "2026-12-02"
---

# Proposal: a-probe-catalogue-is-an-allow-list-not-a-shell

Another occurrence, and a reason, for a probe catalogue that is an allow-list: where a sandbox exempts commands by their exact text, a measurement that needs arguments (which page, which context) cannot be exempted as an open command without exempting everything it could be given. The shape that worked is one fixed script, exempted as written, that validates every argument against the measurement tool's own fixed lists before it starts anything, exits naming the valid values otherwise, never interpolates an argument into a command or a path, writes only to a fresh temporary directory, and stops everything it started on exit, failure included.

## Evidence

One carrier, one owner, 2026-12-02. The visual measurement needs a browser, which runs only outside the sandbox; offered three options (a fixed probe script; the whole visual environment exempted; only the existing full sweep), the owner chose the fixed probe and installed its exemption himself, since the agent cannot write the settings file. The script checks its arguments through the sweep tool's list of pages and contexts before building or starting a database, and prints its output directory as its last line. Overlaps the candidate on sandbox exemptions matching the whole command, which is why the arguments are checked inside the script rather than by the exemption. Literature: not consulted in this run.
