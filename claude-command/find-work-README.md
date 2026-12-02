# /find-work: busybody mode

`find-work.md` turns Claude into the project's busybody. You do not get a menu of
tasks. Claude reads the project's docs and git history, works out the goal and the gap,
finds the next real need (red gates, half-finished work, promised features that are
missing, dead clicks, stale docs), does it, proves it with a gate that could fail,
commits it, and looks again. It only stops when nothing safe is left.

Install: copy `find-work.md` into `~/.claude/commands/`, restart Claude Code, then run
`/find-work` (or `/find-work tests` to focus on a lane).

## What it will not do on its own

It parks these in the worklist's "Your call" section, with what it found, two or three
options and its pick, then moves on to the next safe item:

- pushes, deploys, merges, deleting files or branches it did not create
- anything public, posting, messaging people, spending money
- pricing, cutting content, new mechanics, taste calls
- anything that resets or migrates user data
- changes to rules, hooks or settings

## Running it overnight

Either of these:

```
/loop /find-work
/find-work overnight
```

Start Claude Code in a terminal with permissions pre-approved for the project (for
example an allowlist in `.claude/settings.json`, or a sandboxed machine if you choose to
skip prompts), because nobody is there to click Allow at 3 AM. In overnight mode it
writes the worklist and a short handoff note after every finished item, verifies harder
before ticking anything, and schedules its own wake-up if a turn has to end.

Caveats:

- It needs a live session. If the terminal closes or the machine sleeps, it stops.
- It never pushes, deploys, deletes, changes pricing or posts anything public. Those wait
  for you.
- Context and usage are real limits. It writes a handoff near 150k context, and if you
  track weekly usage it pauses at 80%.
- Check the worklist's **Your call** section in the morning. That is where the decisions
  it could not make are waiting.

## The worklist format

Created if missing at `design-docs/<lane>-worklist.md` (when the project has a
`design-docs/` folder) or `WORKLIST.md` at the repo root. The auto-found section is
overwritten each pass; anything you add by hand is kept.

```
# <Project or lane> worklist (auto-maintained by /find-work)

Goal: <one line>
Last refreshed: <date and time>

## Auto-found (ranked)
| # | Task | Area | Tier | Safe to auto? |

## Your call (needs the user)
- <item>: <what I found> | options: A, B, C | my pick: <X>

## Done (recent)
- <item> - <commit hash> - <evidence>
```

Tiers: P0 broken or red, P1 gap to the goal or bad user experience, P2 polish.
