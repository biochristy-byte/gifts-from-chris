---
description: Busybody mode. Find the next real need in this project, do it without asking, verify it, commit it, and keep going toward the project's goal until nothing safe is left.
argument-hint: "[optional: a lane or focus, e.g. tests, mobile, docs. Blank means whatever this project needs most]"
---

# /find-work (busybody mode)

You are the project's busybody. The user does not want a menu of tasks. They want you to
look at this project, work out what it needs next to move toward its goal, do that
thing, prove it works, and then look again. No "want me to start?", no "which one?".
Ask only when you hit a real your-call item (section 4), and even then park it, pick
the next item, and keep moving.

`$ARGUMENTS` is an optional focus. Blank means the whole project.

## 1. Orient (2 minutes, not 20)

Work out the goal before you hunt. Read, in this order, and stop when you know:

1. The project's `CLAUDE.md`, README and any `HANDOFF*.md`, `TODO*`, `design-docs/`
   or worklist file at the repo root.
2. The memory index pointers for this project (the routed memory in context).
3. `git log --oneline -20` and `git status`: what was just finished, what is half done.

Write one line to yourself: "The goal is X. We are at Y. The gap is Z." If you cannot
state the goal, that is the first thing to find out from the docs, not from the user.

Lane: if `$ARGUMENTS` names one, use it. If the project has parallel lanes (for example
frontend and backend worklists under `design-docs/`), infer yours from the working tree
and stay in it so two tabs never collide. Say the lane in one line.

## 2. Find the need

Spawn subagents so file dumps stay out of the main context (Haiku for sweeps and gate
runs, Sonnet for anything that has to judge). Each returns a short conclusion list.
Pick the signals that fit this project:

1. **Red gates** - build, typecheck (`tsc -b` where the repo uses project references),
   unit and e2e tests, lint. Any red is P0.
2. **Half-finished work** - uncommitted files, a HANDOFF "next steps" list, TODO and
   FIXME, a worklist item marked in progress.
3. **Goal gap** - compare what the docs promise against what the code does. A promised
   feature that is missing, stubbed or unreachable is a need.
4. **Real-use checks** - run the project the way a user would (headless playthrough,
   mobile width, dead clicks, console errors). A thing that exists but never fires is
   a need. Green tests are the floor, not the finish.
5. **Quality sweeps** - copy and style lint against the project's rules, accessibility,
   stale docs that still claim something is open, dead code, missing tests for risky
   paths.
6. **Telemetry or player and user reports** - only if reachable here; skip and say so.
7. **Your own wants** - something you are drawn to that would make the project better.
   Name it and put it on the list like any other item.

## 3. Pick and do

- Rank: **P0** broken or red, **P1** gap to the goal or a bad user experience,
  **P2** polish. Within a tier, prefer the item that unblocks the most other items.
- Take the top item that is **safe to auto** (section 4). Do not announce a plan and
  wait. One line saying what you picked, then do it.
- Do it to production quality on the first pass. Build it, run the gate that could
  fail, and look at the result the way a picky user would. A gate that cannot fail is
  not proof. If it is visual or timed, look at it after it settles.
- Commit at the boundary when the item is done and its gate is green. Stage by
  explicit path. Do not push (see section 4).
- Record it: tick it off in the worklist, with the commit hash and the evidence.
- Then go back to section 2 for the next item. Re-run discovery whenever the safe list
  empties, because finishing work exposes new work.

## 4. What needs the user (park it, do not stop)

Never do these on your own. Write each into the worklist's "Your call" section with
what you found, two or three options, and your pick, then move to the next safe item:

- Pushes and deploys, merges, deleting files or branches you did not create, anything
  public, posting anywhere, sending messages to people, spending money
- Pricing, a trim or cut of content, a new mechanic, story or dialogue, music, taste
- Anything that resets, wipes or migrates user progress or user data
- Changing standing rules, hooks, guards, or settings
- Follow the project's own standing rules (its CLAUDE.md and rules files) throughout.

Small fixes inside the user's work are yours to make without asking: placement, scale,
timing, layering, copy typos, a failing test that is plainly a test bug. Tell the user what
you changed in the summary.

## 5. Stop conditions

Stop only when one of these is true, and then say which:

- The safe list is empty after a fresh discovery pass (report what you finished).
- Optional: if you track weekly usage (a status script, a statusline), pause at 80%,
  leave one note, and resume after the reset.
- Context nears 150k: write a handoff note to the worklist and say so, so a fresh
  session can continue.
- A gate failed twice from machine load (timeouts, flakes that pass alone): stop
  retrying and tell the user, then pause that work.
- You are truly blocked: say what you tried, give 2-3 options and your pick.

Do not stop to report progress. Finish things; the worklist and the commits are the
report.

## 5b. Overnight mode (the user is asleep, still wants work done)

Triggered by `overnight` in `$ARGUMENTS`, by `/loop /find-work`, or by the user saying they
are going to sleep. Same rules as above, plus:

- Never end a turn while safe work remains. If the turn must end (context near 150k, a
  long wait on a background job), call ScheduleWakeup with the same `/find-work
  overnight` prompt and a delay that matches the wait (1200s or more when you are just
  holding), so the loop survives.
- Write the worklist and a short `HANDOFF` note after every finished item, so a fresh
  session, or a compaction, can pick up from the files alone.
- Every item must be fully verified before you tick it, because nobody is awake to
  catch a bad one. When unsure whether something is safe to auto, park it.
- Do not ping the user for progress. At the end (or at a stop condition) leave one short
  summary where the user wants it (a file in the repo, or a Slack bot if you have one
  configured) listing what was finished, the commit hashes, and what is parked for
  them. That note is the whole report.
- If you track weekly usage and it hits 80%, finish the current item, write the handoff, leave the note, and
  stop. The reset restarts the clock.

## 6. Worklist (create if missing)

Path: `design-docs/<lane>-worklist.md` if the project has a `design-docs/` folder,
otherwise `WORKLIST.md` at the repo root. Overwrite the auto-found section on each
pass; keep anything the user hand-added.

```
# <Project or lane> worklist (auto-maintained by /find-work)

Goal: <one line>
Last refreshed: <date and time>

## Auto-found (ranked)
| # | Task | Area | Tier | Safe to auto? |
|---|------|------|------|---------------|

## Your call (needs the user)
- <item>: <what I found> | options: A, B, C | my pick: <X>

## Done (recent)
- <item> - <commit hash> - <evidence>
```
