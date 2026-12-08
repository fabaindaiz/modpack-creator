---
# bundle-proposal: a change this repository offers to the agent-guides bundle. Only the home repository integrates it; nothing here is guidance.
proposal: p-2787bdee2a
bundle: agent-guides
carrier: r-7985ee
base: 0.0.43
digest: 6a21de0143e9
kind: method
action: extends
target: plan
topic: continue-orchestration
lacks: a carrier of another owner
seen: "2026-12-08"
---

# Proposal: plan

The human's own statement of how "continue" on a plan in course must work, to be carried into the plan and next skills as written here, beside the shorter rule an earlier proposal from this carrier gave. When "continue" lands on a plan in course, the agent orchestrates the rest of it without asking whether to, in six steps the human named: (1) verify what is blocked: classify every task as done, ready, or blocked, and name what blocks it, another task or a gate the human owns; (2) split the ready work into lanes by disjoint files; (3) run the lanes with parallel agents up to the delegate limit, the main thread orchestrating, reviewing and committing on the gate; (4) continue with the blocked tasks as soon as what they waited on lands, without a new order; (5) review as each part closes, in a fresh context, fixing the findings test-first and running another round on the fixes until no important finding is left; (6) verify at the end that no error and no observation is left pending: each one fixed, parked with a record id, or refused with a reason. The human's own words for the goal: automate it as far as the proposed rules allow. Where this parts from the open candidate on continuous review over unattended autonomy: here the review is continuous inside the unattended run, at each closed part, not a reason to stay attended.

Suggestions for the release, each a mechanism rather than a sentence: (a) the next skill, on a short "continue" with a plan in course, hands to the plan skill's unattended run instead of offering three actions and waiting; (b) the plan template gains a state column that names, for each blocked task, the task or gate it waits on, so step 1 is a read of the table and the run can relaunch a task when its blocker's row turns done; (c) the template names a review per milestone, with its rounds counted in the actual column; (d) the close tool fails when a review finding or a human observation of the session has no destination (fixed with its commit, parked with an id, refused with a reason), which turns step 6 from discipline into a check; (e) a block the host imposes (a path the sandbox will not write, a command it will not run) is treated as a gate the human owns: the run prepares the exact commands, keeps going with what does not depend on them, and hands them over together in the final message.

## Evidence

The human wrote the six steps mid-turn, after typing "continue" on a multi-task plan and seeing the agent run the ready tasks one after another in a single thread, stop after each batch, and wait to be told to review and to take the findings. The rule was then written into this carrier's root instruction file and into local overrides of the plan and next skills, and the rest of the plan ran under it: the remaining tasks closed, two fresh-context review rounds ran (the second on the fixes, finding two more important defects the first round's fixes had introduced or left), every finding was fixed test-first, and nothing was deferred. Observed gaps the suggestions answer: the run was still serial until the rule existed; the delegate limit was exceeded once in an earlier session and only the close's check saw it; the final merge was cut by the host's write-deny on the skills folder, which left the run waiting on the human with no prepared command. Literature: the levels-of-automation literature (Sheridan and Verplank, 1978; Parasuraman, Sheridan and Wickens, 2000) is the frame: the human sets the gates and is called only at them; the review-per-increment step follows the inspection literature (Fagan, 1976), where defects found at the closing of each part are cheaper than at the end.
