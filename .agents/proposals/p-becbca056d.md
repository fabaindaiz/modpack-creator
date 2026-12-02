---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-becbca056d
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: method
action: extends
target: prompt-context
topic: usage-data
lacks: a carrier under a second owner; the space-in-path behaviour of the host's write list, tested
seen: "2026-12-01"
---

# Proposal: prompt-context

A standard rule for every carrier, plus what the tool needs so the rule holds everywhere. **The rule:** a carrier whose agent runs under a sandbox that confines writes grants write to its own usage folder only, `<usage state dir>/<carrier id>`, in its project-level host settings, through the host's documented list of extra writable sandbox paths; on macOS that folder is `~/Library/Application Support/agent-guides/<carrier id>`, and it is created before the entry is added. Never the whole tool folder, because one carrier's agent must not be able to write another carrier's data; never the folder of the consent file, because an agent must not be able to grant itself consent to collect data. **Why per carrier is enough:** the tool writes every record of a carrier under that carrier's folder; the only write above it is the root ignore file, made once when missing; the tool refuses any store path under a version-control folder, so the store cannot move into a repository; and the general state-folder variable moves the state of every program that reads it, so it is no fix. **What the tool should do:** when a usage write is refused, print the exact settings entry that would admit it, instead of losing the record in silence, and never retry elsewhere; `usage show` reports whether the current session can write the store, so a close can say "usage on, store unwritable" instead of reading zero records as zero use; the consent and setup text names the entry beside the consent step; optionally, verify or the local check warns when consent is on, the store is unwritable from the session and no such entry exists.

## Evidence

- **Scope:** one carrier, one owner, who asked for it as a standard agent rule rather than a local fix (2026-12-02).
- **The session log:** four entries record the usage write refused, two of them in this period, a close and a feature session; the carrier's triage of the newest release deferred adopting usage measurement for the same reason, and an earlier harvest from this carrier proposed the friction.
- **On this machine:** this carrier's own usage folder was never created, while folders of other carriers exist under the same root, written by sessions that ran without a sandbox.
- **The tool's code, read 2026-12-02:** the per-carrier state directory holds every record file and the measures file; the store writer refuses a path with a version-control folder among its parents; the root ignore file is written only when missing.
- **The host's documentation, read 2026-12-02:** the sandboxing and settings pages document the list of extra writable paths, home-relative paths, merging across settings levels, and reload without a restart.
- **Applied here:** this carrier now follows the rule; the owner adds the entry, since the agent cannot write the settings file.
- **ASSUMPTION, unverified:** a path containing a space works in the list; the documentation is silent, and it is tested by writing a file there from inside the sandbox once the entry is in place.
- **Not worked around:** under the carrier's rule, a denied permission is reported, not dodged.
