---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-fbbd2d568e
bundle: agent-guides
carrier: r-7985ee
base: 0.0.40
digest: 75ca4fc94f1b
kind: method
action: extends
target: repeated-friction-becomes-a-build-check
lacks: the outcome after installation; a carrier under a second owner
seen: "2026-12-02"
---

# Proposal: repeated-friction-becomes-a-build-check

A number for raising a rule's rung: a rule against shell commands that feed a script through standard input (a heredoc, a bare interpreter reading its input) was broken in eight sessions over about two months, by the main agent and by delegates whose prompts repeated it, before it was raised to a pre-tool hook that refuses the command and says to write the script to a file. The hook's placement answers the ladder's narrowing about a mechanism the actor can bypass only in part: its registration lives in a settings file the agent cannot write, which the owner installed by hand, but the script itself had to live in an ordinary tracked folder, because the sandbox keeps the host's own hooks folder read-only to the agent, so the agent could still edit what the hook runs (held by review and the script's own tests). An unreadable payload never blocks, so a hook defect cannot stop the session.

## Evidence

One carrier, one owner. The session log has eleven entries that mention the symptom (heredocs, a bare interpreter, standard input), counted with the bundle's count command; the owner's decision record says eight sessions broke the rule. In the last three sessions before the hook: one empty heredoc by the main agent and one by a delegate whose brief forbade it; a delegate running a bare interpreter, the third in one session; three delegates in another. Offered as a question with the recommendation to build it, the owner took it (2026-12-02). An earlier proposal from this carrier counted the same rule and recorded the hook as waiting on the owner; this closes that. Outcome after installation is not measured yet. A neighbour in the same shell-construct class stays on the lowest rung: an inline interpreter script (`-c`) holding backticks inside double quotes, which the shell runs as command substitutions before the interpreter sees the text. Three log entries record it, one in this period, where it deleted three passages of a tracked document that were restored by hand; the carrier's answer was a written rule (edit text with the editor tool, never through `-c`), so it is a candidate for the same hook, which today refuses only standard input. Literature: the ladder's own sources (hierarchy of controls) already in the method.
