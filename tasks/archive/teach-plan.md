# Implementation Plan: teach (see what fails, write the rule, check it worked)

Source spec: `spec/SPEC-teach.md` (approved 2026-12-15, all recommendations taken).
Branch: `v2`. Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

Close the teaching loop for any collection: record every redo, count each trait's failures under
the rule in force, let Claude propose a rule and a person save it on `/teach`, and have the next
picture use it without a restart.

Baseline on `v2` (`466d515`): lint clean, 327 passed, goldens byte-identical.

## Architecture Decisions

- **Record feedback first.** Redos, refines and restarts are recorded before anything counts
  them. It happens once, in `Studio.make`, so the page, the chat tools and the review desk all
  record the same way. It is written only after the new run succeeds, and skipped if that run
  already has an entry (the grid records its chips first).
- **Typed notes must not change Claude's score.** Prescreen treats any `rejects` entry as a
  redo, even if that run is later approved. An entry with no reasons therefore never outranks an
  approval of the same run. Entries with chips behave as today.
- **One way to make a picture.** The desk's background redos call `Engine.run` directly and would
  miss a newly saved rule. They move to `Studio.make`, which re-reads changed files. Batch and
  bake-off keep the rules they started with.
- **Re-reading is cheap and safe.** `Studio` compares the modification times and sizes of the
  pack's files, and loads only on a change. Invalid files refuse the run before any payment.
- **The layout change is its own commit.** `collection.toml` is rewritten by `save_collection`
  with no data change, before any code can save a rule.
- **Restarted runs still count.** `restart` moves old runs to `runs-archive/`; evidence reads
  them there. Run numbers are never reused, so they can't be confused.
- **Review moves as it is.** `review.py` takes an `approve` callable from the desk, so `teach`
  never imports the desk and `gallery` can replace it later. `App` keeps the attributes the
  server tests use.
- **Import direction:** `page` → `desk`, `teach` → `studio` → `engine`. `studio` never imports
  `teach`.
- **No real rule is saved during this work.** Tests and the real run save into a temporary copy
  of `character/`.

## Task List

### Phase 1: Feedback and live rules
- [x] T1: `fraug.teach` package; prescreen and the report move in, each using the right collection
- [x] T2: every redo is recorded with its note
- [x] T3: `collection.toml` rewritten in the tool's layout (no code, no data change)
- [x] T4: a changed pack is used by the next run

### Checkpoint 1
- [x] Lint, tests, goldens; prescreen output for the first collection equals the baseline
- [x] Page and chat pick up an edited rule in a temporary copy, without a restart

### Phase 2: Evidence, guide, rules
- [x] T5: trait records and candidates; `fraug rules` uses them
- [x] T6: the trait guide moves into `character/`
- [x] T7: save and propose rules; `fraug teach list | show | propose`

### Checkpoint 2
- [x] Lint, tests, goldens; the command line works on the real repo; `character/` unchanged by it
- [x] Review with owner (accepted 2026-12-15)

### Phase 3: The page
- [x] T8: review leaves the desk
- [x] T9: `/teach` replaces `/traits`
- [x] T10: the "Try it" button
- [x] T11: whole-loop test, boundaries, docs

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-teach.md` checked
- [x] Real run: page, commands and review work, $0.00 spent, `character/` unchanged; no paid click
- [x] Owner review (accepted 2026-12-15); then the `gallery` spec

## Dependency graph

```
T1 ──→ T5 ──→ T7 ──→ T9 ──→ T10 ──→ T11
T2 ──→ T5      ↑      ↑
T3 ────────────┤      │
T4 ────────────┘      │
T1 ──→ T6 ────────────┤
T1, T4 ──→ T8 ────────┘
```

T1 to T4 touch mostly separate code, but run in order: one commit each on one branch.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A saved rule is wrong and shapes paid pictures | High | Only a person saves; prompt preview first; one-line git diff; the record restarts so a bad rule shows up |
| "Try it" spends more than shown | High | Same cap reservation as every run; at most 5 runs of one try; a test compares the button's cost with the ledger |
| A test or the real run edits the real `character/` | High | Temporary copies only; each checkpoint checks `git status character/` |
| Moving `prescreen.py` breaks documented commands | Med | `skill/SKILL.md` names `python -m fraug.prescreen`; T1 changes those lines to `fraug prescreen`. The published `fraug-skin` changes only when exported again |
| Old items don't fit the new counting | Med | Old `rejects` entries and `note.txt` are read; missing prompts count as "no known rule" and are left out when a trait has one |
| Evidence is slow with thousands of items | Med | One pass over the library per request; T5 times 3,000 generated items, target under 2 seconds |
| This machine's library has 3 items, so `/teach` looks empty in the real run | Low | The real run checks it opens and answers; a temporary library with made-up reviews shows it full |

## Open Questions

None. The owner settled all four on 2026-12-15.
