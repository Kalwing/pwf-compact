---
name: compact-pwf
description: Use when planning-with-files files (task_plan.md, findings.md, progress.md) grow too big, when the "[pwf-compact] Planning files over the size limit" hook line appears, when the user asks to compact, condense or archive the pwf/planning files, or when a pwf file cites an id like P12, F07 or S31 that lives in plan_ref/.
---

# pwf-compact

Keeps the planning-with-files (pwf) files short. Closed work moves **verbatim** into `plan_ref/`
under a permanent id, so nothing is lost. The pwf files keep only what is live, plus one-line
pointers to those ids.

## The layout

```
<plan dir>/                 project root, or .planning/<id>/ in parallel-plan mode
  task_plan.md  findings.md  progress.md      live: open work + one-line index of closed work
  plan_ref/                                   gitignored, append-only archive
    plan.md      [P01] [P02] …   closed task_plan sections
    findings.md  [F01] …         closed findings
    progress.md  [S01] …         closed session logs
```

Each `plan_ref` file opens with an index table, then the sections, each heading tagged
`## [P07] …`. Find one with `grep -n '\[P07\]' plan_ref/plan.md`. Ids are never reused or
renumbered, so a citation stays valid forever.

## The script

Every command below is `scripts/pwf_compact.py`, in this skill's own folder (the base directory
shown when the skill loads): run `python3 <skill folder>/scripts/pwf_compact.py <cmd>` from the
project root. It is written `pc <cmd>` below. `python3 … --help` lists the commands.

## Reading a cited id

When a pwf file says `(P16)` or `see F31`, and the detail matters for the step at hand, print it:
`pc show P16 F31` (no regex, case ignored, a `##` section comes with its `###` children). To find a section by topic, read the index
at the top of the `plan_ref` file. S-ids are archive order, not the session numbers in the titles.

Treat a shown section as history: its "next", "open" or "uncommitted" lines describe the day it
was written. Lines starting `> **pwf-compact note` were added later and correct it. The pwf files
win over plan_ref.

## Compacting

1. `pc check`: sizes against the limit (`PWF_COMPACT_LIMIT_KB`, default 30 kB per file).
2. Read the three pwf files in full and sort each section:
   - **Live** (stays): goal, Next Step, the phase in progress, open questions, items deferred or
     parked, unchecked boxes still wanted, standing notes and gotchas that are still true,
     decisions still in force, the last one or two sessions of progress.
   - **Closed** (moves): phases that are complete (committed, if the user commits), superseded
     "state"/"next step" blocks, findings that a finished phase acted on, older session logs.
   - **Mixed** (a closed section holding a live item): first copy the live item into the right
     live section of the pwf file (open items, standing notes) and add the section's future id
     afterwards; then move the section whole. Never trim or rewrite the section itself.
   - **Sweep each section you are about to move** for items that are still open:
     `[ ]` boxes, "open question", "not decided", "left for the user", "deferred", "later",
     "parked", "to do". Each one is either still open (copy it to Open items with its id) or
     answered somewhere else.
   - **Before keeping an item as open**, grep all three files and `plan_ref/` for its key words:
     a question asked in findings is often answered later in a progress session. An item answered
     there is closed; cite where it was answered. If the archived text still says "open", add
     `pc note <id> "decided on <date>: …, see S37"` so a later reader of the archive is not misled.
   - **A live section that is wrong today** (an old test baseline, a decision a later phase
     overturned) stays live: rewrite it to today's truth, citing the id where the change happened.
     A finding that only describes old code is closed: move it.
3. `pc list <file>` shows the headings, then `pc archive <file> "<heading text>" …` moves sections.
   Each match is a substring that must hit exactly one `##`/`###` heading. A `##` takes its `###`
   children, and every heading moved gets its own id. A live `##` holding closed `###` children
   (a "Standing notes" with old phases under it): archive each `###` by its own heading. Ids are
   given in file order, not in the order of the arguments. The script prints the ids it assigned;
   on a refusal nothing moved: fix the match.
4. The script has rewritten the file: read it again, then fill in the pointers in the pwf files
   with the printed ids (layout below).
5. `pc verify`: every `Pnn`/`Fnn`/`Snn` cited in the pwf files must exist in plan_ref (exit 0).
6. Log one entry in progress.md: what moved, which ids, sizes before and after.

The script itself creates `plan_ref/`, rebuilds the index, adds `plan_ref/` to `.gitignore` and
refuses to write if the moved text would differ from the original.

### What the pwf files look like after compacting

`task_plan.md`, in this order:
- `## Goal`, `## How to read this file` (one paragraph: closed work is in `plan_ref/` by id; print
  one with the compact-pwf skill's `show` command, e.g. `show P19`). Write no install path there:
  it differs between machines.
- `## Next Step` (the live state) and `## Current phase` (the `### Phase N` in progress, with its
  `**Status:**` line, or "(none)").
- `## Open items`: one bullet each, with the id where the detail lives: `… not decided (F31).`
- `## Closed phases`: a table `| Phase | What | Commit | Ref |`, one row per closed phase.
- `## Decisions that still hold`, `## Standing notes`, `## Errors Encountered` (live rows only).

`findings.md`: findings still true and still used, then `## Index of closed findings`: **one row
per id**, `| id | finding |`. Write each row from the section itself (`pc show <id>`):

- **The conclusion.** What was found or decided, and its outcome, such as "fixed in Phase 46" or
  "became Phase 38".
- **The names someone would search for:** class, method, config key, file, a key number.

A topic label ("slow details.html") is not a row. Bad: `F07 | Slow details.html`. Good:
`F07 | Slow details.html: GET merge-candidates mapped all 443 OPEN candidates, each re-running
findMatches → 1 000–2 000 queries per load. Fixed: ?targetStructureId=, snapshot table.`
Rows that are written well answer most questions without a `show`. Two ids may share a row only
when they cover one finding split over two headings.

The `What` cell of the Closed phases table follows the same rule, but shorter: what changed, not
the phase's title.

`progress.md`: `## Session index (closed)` (`| ids | dates | what happened |`), then the last
sessions in full.

## Starting a new plan

Lay out a new `task_plan.md` like the one above from day one (Goal, How to read, Next Step,
Current phase, Open items, Closed phases, …), so the first compaction only moves sections.

## Expected side effects

- The planning-with-files hook prints `PLAN REGRESSED: task_plan.md lost N checked item(s)` on the
  next turn. Moving closed phases out causes it; it is advisory. Say so in one line to the user.
- An attested plan (`/plan-attest`) changes hash: re-attest once the user approves the result.

## Common mistakes

| Mistake | Instead |
|---|---|
| Summarising a section by hand into plan_ref | Only the script writes plan_ref: verbatim, with ids |
| Moving a section that still holds an open item | Copy the item into Open items first, citing the id |
| Rewriting or deleting old plan_ref sections | Append-only; a later correction goes in the pwf files |
| Citing an id before running `archive` | Use the ids the script printed, then run `verify` |
| Compacting in the middle of a step | Finish the step, then compact |
| Grepping plan_ref with `\|` alternation (a shell hook may rewrite grep) | `pc show <id>`, or the index table |
