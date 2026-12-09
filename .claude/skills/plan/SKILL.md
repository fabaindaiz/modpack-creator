---
# Installed by bundle.py install-skills from the bundle's base and the LOCAL.md beside it; edit LOCAL.md, never this file; sha256 a2d4ae2bc18658c9
name: plan
description: "Use when the user asks for a plan for work beyond one sitting, asks what it would cost, or asks to run a plan unattended: prices each task, measures it against earlier plans, declares the gates, proposes the split. Not for one-answer work."
allowed-tools: Bash, Read, Grep, Glob
topics: ["delegated-implementers"]
when_to_use: "«continúa», «sigue», «dale» sobre un plan en curso: correrlo solo hasta el final (d-7985ee-681709)."
---

# Plan

A plan is worth what it predicts. So it carries its own measurements, it says in advance where it must
stop, and it never quietly improves its own forecast.

## 0. The decisions first, where any are open

A turn that asks for a plan outright belongs here, and the decisions inside it do not stop being
decisions: run the `decision-review` round first, and write a plan over answers rather than over
guesses (d-5ed7e8-b32f46). Where every decision the work implies is already settled, say so in one line and
go to step 1.

## 1. Measure before showing anything

Run `bundle.py plan calibrate` over the plans this repository already has. It prints the ratio of actual
to estimate over their finished rows. **State that ratio in the plan**, beside the estimates, and leave
every estimate as it was made: the comparison is the only honest thing a plan's table holds, and an
estimate rewritten mid-run destroys it.

An estimate with no measured ratio behind it says so.

## 2. Answer what a probe can answer before asking the user

An unknown a read-only probe settles in minutes is settled, not asked. One that would move tasks around
opens a priced spike with its own row. Everything else goes to the user.

## 3. Declare the gates, in *The owner's*

A gate is a decision the run may not take: a design rule, a contrast, a figure in the frame, a merge no review has
read, a forced push, a release, a real device, a production system, anything not reversible in ten minutes. Each one names the
tasks that wait on it.

**A gate discovered by walking into it was not declared, and the run has already guessed.**

## 4. Propose the split

By disjoint file sets, one branch per lane, each priced with its model. The `lanes` skill does this and
writes the declaration the close checks. A plan whose tasks go to delegated implementers loads
`.agents/method/topics/delegated-implementers.md` and points each brief at the repository's standing
implementer rules.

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

## 6. Close the loop

When the plan ends, write each task's actual beside its estimate, and the rounds each milestone's review took. The
next plan's calibration is only as good as that column; a cell still `pending` is asked for, not left.
