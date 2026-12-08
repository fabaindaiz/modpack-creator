---
when_to_use: "«continúa», «sigue», «dale» sobre un plan en curso: correrlo solo hasta el final (d-7985ee-681709)."
---

## 5. Running unattended

In this repository the owner gave this ahead of time (d-7985ee-681709): a short "continue" ("continúa", "sigue")
on a plan in course runs it unattended to its end, without asking whether to. Then:

1. **Read the plan.** Each task is done, ready, or blocked (waiting on another task, or on a gate in *The owner's*).
2. **Split what is ready into lanes** with the `lanes` skill, by disjoint files, at most three agents at once
   (`[delegates]` in `.agents/carrier.toml`). The main thread orchestrates. Agents never commit: the orchestrator
   runs `./scripts/check.sh` and commits chained on it, and updates the task's row.
3. **When a task lands**, launch at once what waited on it, without asking again.
4. **When a milestone closes**, run a fresh-context review and fix its findings test first. Then run another round
   on the fixes, until no important finding is left. A minor finding is fixed, or parked in `docs/roadmap.md` with
   its reason.
5. **A gate of the owner's stops only what depends on it.** Its questions are gathered into one message at the end,
   each with its recommendation, an example and a price.
6. **A failing gate stops the run**, not only the task.
7. **Verify the end:** `./scripts/check.sh` and `./scripts/test-mongo.sh` green; no finding or observation without
   a destination; the plan, the roadmap and the log current; the branch pushed. Only then merge into `main`
   (fast-forward) and report what was done and what was not, task by task, each estimate beside its actual.
