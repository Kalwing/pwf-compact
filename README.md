# pwf-compact

A companion to [planning-with-files](https://github.com/OthmanAdi/planning-with-files) for Claude Code.

planning-with-files keeps an agent's memory in `task_plan.md`, `findings.md` and `progress.md`.
On a long project those files only grow: after a few weeks they can reach hundreds of kB. Every
reset then reads all of it, and the plan head injected before each tool call fills up with old
status lines.

pwf-compact moves closed work out of the live files **verbatim** into a gitignored `plan_ref/`
archive, under ids that never change (`P07`, `F31`, `S37`). The live files keep the open work and
one line per closed item that points to its id. A prompt hook warns when a file passes a size limit.

```
task_plan.md  findings.md  progress.md     live: open work + an index of closed work, by id
plan_ref/                                  gitignored, append-only
  plan.md      ## [P01] Phase 2 — …        closed plan sections, word for word
  findings.md  ## [F01] …                  closed findings
  progress.md  ## [S01] …                  older session logs
```

## Install

```
/plugin marketplace add Kalwing/pwf-compact
/plugin install compact-plans@pwf-compact
```

From a local clone: `/plugin marketplace add /path/to/pwf-compact`. Needs `python3` and `sh`.

## What you get

- **The `compact-pwf` skill.** It tells the agent how to sort live from closed, how to keep open
  items from getting lost in old sections, and what the compacted files look like. Claude uses it
  when the hook warns, when you ask to compact the planning files, or when a file cites an id.
- **A size hook** (UserPromptSubmit): silent until one of the three files is over
  `PWF_COMPACT_LIMIT_KB` (default 30). Then it adds one advisory line. It never blocks a prompt.
- **`skills/compact-pwf/scripts/pwf_compact.py`**, which does all writing to `plan_ref/`:

| Command | Does |
|---|---|
| `check` | Sizes of the three files against the limit (exit 3 if one is over) |
| `list <file>` | The `##`/`###` headings of a file, with their sizes |
| `archive <file> "<heading>"…` | Moves sections verbatim to `plan_ref/` with the next ids, rebuilds the index, gitignores `plan_ref/`. Refuses ambiguous or overlapping matches and already-archived sections, and writes nothing if the moved text would differ from the original |
| `show <id>…` | Prints archived sections by id |
| `note <id> "<text>"` | Adds a dated, marked line under an archived heading (e.g. "decided later, see S37"), without changing the section |
| `verify` | Checks that every id cited in the live files exists in `plan_ref/` |

The plan directory is found like planning-with-files does it (`PWF_PLAN_ROOT`, `PLAN_ID`,
`.planning/.active_plan`, newest `.planning/<dir>`, else the current directory).

## Expected side effects

- planning-with-files prints `PLAN REGRESSED: task_plan.md lost N checked item(s)` after a
  compaction, because completed phases left the file. It is advisory.
- An attested plan (`/plan-attest`) changes hash: re-attest after reviewing the result.
- `plan_ref/` is gitignored, so it stays on the machine where it was written.

## Results on a real project

Measured on one project's planning files (231 kB, 50 phases):

| | Before | After |
|---|---|---|
| Size of the three files | 231 kB | 20 kB |
| Full read after a reset | ~58k tokens | ~5k tokens |
| Plan head injected before each tool call | 3.9 kB | 1.8 kB |

- **Recall.** Two fresh agents were asked five questions whose answers sat in closed sections.
  One question was a trap: an old finding still called a decided question "open". The agent
  given the compacted files and the original agent both answered 5/5 and caught the trap.
- **Compaction.** An agent following the skill compacted the 231 kB to 19 kB. All 50 moved
  blocks were verbatim, and every citation resolved.
- **Lesson.** The risk is in judgment, not in the archive. Compactions missed items that were
  still open, or kept items that a later session had answered. The skill now sweeps each section
  for open phrases before moving it, and checks for later rulings before keeping an item as open.

## Tests

```
sh tests/run.sh
```

The tests build throwaway planning files in a temp dir. They cover verbatim moves, id order, the
refusals, fenced headings, `show`, `note`, `verify` and the hook.

## License

MIT
