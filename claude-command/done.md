---
description: Permanently mark work as finished in the done ledger, and fix every stale doc that still claims it is open.
---

# /done

Close something out so it never resurfaces in a status sweep again.

The ledger lives at `~/.claude/worklog/ledger.jsonl`. The rules that govern it are in
`~/.claude/worklog/PROTOCOL.md` (copy it from `done-worklog/PROTOCOL.md` in this
repo). Read the protocol if anything below is ambiguous. If the ledger does not exist
yet, create it as an empty file.

`$ARGUMENTS` is what the user wants closed, in their own words. It may be a board item,
a commit, a decision, or just a sentence like "we already replied to those people."

## 1. Identify what is being closed

Resolve their words to a concrete item. If it maps to something on a task board or in a
repo todo doc, use that item's wording. Pick a stable kebab-case `id`. If an id for this
already exists in the ledger, reuse it exactly: a repeat close is a correction, and
corrections append rather than overwrite.

If the request is ambiguous between two different items, ask. Otherwise pick the most
likely reading and say which one you picked.

## 2. Establish evidence, but do not stall on it

Evidence in descending order of strength:

1. A commit hash, a `file:line` that proves the new state, or a command output
2. A dated record (an email log, a chat message, a bug-log annotation)
3. The user saying so

**The user saying so is sufficient to close.** Do not withhold the close pending
verification, and do not make them prove it. Write the line immediately with them as the
source, then verify in the background if it is cheap to do so, and append a verification
line when it lands.

If verification later contradicts them, say so plainly and append a correcting line. That
is the mechanism working, not a conflict.

## 3. Append the line

One JSON object, one line, appended to `ledger.jsonl`. Never rewrite the file, never
reformat existing lines, never delete. Use forward slashes in any path.

Required: `id`, `title`, `project`, `state`, `date` (today, from the clock, not a guess),
`by`, `evidence`. Include `stale_records` whenever a doc still claims it is open.

## 4. Fix the upstream records in the same turn

This is the part that prevents the failure this system exists for. Search for whatever
still describes the item as open and correct it:

- Repo todo and backlog docs (`TODO.md`, `docs/*todo*.md`, a bug log, a worklist file)
- Your memory or notes store, including any index line that mentions the item
- Any board or tracker document that lists the item

For a multi-file sweep, spawn a subagent to locate the stale mentions and return only
the paths, then make the edits yourself. Keep the main context lean.

List every record you corrected. If one could not be fixed, name it in `stale_records`
so the next reader can find it.

## 5. Report

Two or three lines. What was closed, what evidence backs it, which stale docs got
corrected. No ceremony.

## Closing several at once

If the user lists multiple items, close them all in one pass: append all the lines, then
do a single sweep for stale records covering the whole batch. Report as a short table.
