# The done ledger

`ledger.jsonl` (kept at `~/.claude/worklog/ledger.jsonl`) is the single permanent record
of what is finished. It exists because of a common failure: a status sweep reports work
as open that was already done. The sweep read a todo doc, a bug log and a notes store,
and every one of them still described a world that had already changed.

The lesson is not "search harder." It is that **finishing something and recording that
it is finished are two separate acts, and usually only the first one happens.**

## The four rules

**1. Read the ledger before claiming anything is open.**
Any status report, backlog sweep, audit, or "what should I work on" answer reads
`ledger.jsonl` first and subtracts everything in it. A task doc that disagrees with the
ledger is stale, and the ledger wins.

**2. Closing something writes a ledger line in the same turn.**
Not later, not at the end of the session. If it shipped, replied, got decided, or got
cancelled, it gets a line before moving on. This applies to verbal closes too: if the
user says "we already did that," that is a close, and it gets written down immediately
with the user as the source. The user saying so is sufficient to close. Verification can
follow, and gets appended as a later line.

**3. Fix the upstream record in the same turn.**
The ledger line is not enough on its own, because the stale doc keeps misleading the
next reader. Every close also edits whatever still claims it is open, and lists those
locations in `stale_records`. If the upstream record cannot be fixed right then, the
`stale_records` field is what makes it findable later.

**4. Append only. Never edit or delete a line.**
Corrections are new lines with the same `id`. The last line for an id wins. This keeps
the history of what was believed and when, which is the only way to catch a bad close.

## Line format

One JSON object per line (JSONL), no pretty-printing:

```json
{"id": "kebab-case-stable-id", "title": "What was finished, in plain words", "project": "my-app", "state": "done", "date": "YYYY-MM-DD", "by": "user", "evidence": "Commit hash, file:line, a quote from the user, or how it was verified", "stale_records": ["Any doc that still claims this is open"], "note": "Optional"}
```

- `id`: stable kebab-case. Reuse it exactly for corrections and verification lines.
- `state`: `done` (finished), `wontdo` (deliberately dropped, so it stops resurfacing),
  or `superseded` (replaced by different work, with the replacement named in `note`).
- `by`: `user` or `claude`.
- `evidence`: strongest available, in this order: commit hash or `file:line` or command
  output; a dated record; the user's own word.
- `stale_records`: every doc that still claimed the item was open, fixed or not.

## Corrections and verification

Never rewrite history. If a close turns out to be wrong, or a verification lands later,
append a new line with the same `id` and a `note` saying what changed. The last line for
an id wins when the ledger is read.

## Using it

`/done` appends a line and fixes the upstream records. Re-running it for an existing id
appends a superseding line rather than editing history.

A board or dashboard that renders this ledger is a view, not a source of truth. Ticking a
box in a browser is invisible to Claude and closes nothing. Saying it out loud, or
running `/done`, is what closes it.
