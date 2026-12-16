# Implementation Plan: fork-kit (your own character, from nothing)

Source spec: `spec/SPEC-fork-kit.md` (approved 2026-12-15, all recommendations taken).
Branch: `v2`. Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

First make the engine truly independent of fraug: its tests pass with any character, and a
character may have no collection. Then the two commands, which become simple once that holds. Last,
the guide, and a check in CI that a new project really works.

Baseline on `v2` (`657fc92` + this plan): `make lint` clean, 462 passed, `gallery OK`, goldens
byte-identical.

## Architecture Decisions

- **Independence before commands (T1 to T4).** `new-character` copies the engine's tests, so they
  have to pass without fraug first. Otherwise every new project starts broken.
- **In `tests/`, the default character is the robot.** One fixture in `conftest.py` points the
  default character at `tests/fixtures/`. The fake chain gets a made-up policy, and its fingerprints are
  computed from it. Tests keep their names and what they check.
- **A stand-in for "no collection".** `character.collection` returns empty rules (no dropped words,
  no traits) instead of `None`. The prompt code stays as it is, and only code that needs a policy
  asks whether there is one.
- **The engine's paths are one list**, `ENGINE_PATHS`. `new-character` copies it, `update` replaces
  it, and a test says every tracked file is either in it or on the short list of what stays behind.
- **A new project is copied from git, not from disk.** `git ls-files` decides, so a key or a picture
  in the working folder can't get in. It's built beside its destination and renamed into place.
- **`update` uses `git restore --source REF --staged --worktree`** on those paths. It needs no shared
  history, also removes files, and can be undone before the commit. The new version's own list of
  paths is used, so a later engine can add a folder.
- **The whole-project test runs on its own** (`make test-kit`, a separate CI step). Inside the normal
  suite, a new project's tests would make another project, and so on.

## Task List

### Phase 1: An engine without fraug
- [x] T1: fraug's own tests move to `character/tests/`
- [x] T2: the engine's tests use made-up characters
- [x] T3: a character without a collection: pack, sources and engine
- [x] T4: a character without a collection: page, chat, commands and skill

### Checkpoint 1
- [x] The suite passes on a throwaway copy whose `character/` is the robot, and one with the mascot
- [x] Review with owner

### Phase 2: The two commands
- [x] T5: words: the article, the plural and the page's heading
- [x] T6: the starter files and `make_project`
- [x] T7: `fraug new-character`
- [x] T8: `fraug update`

### Checkpoint 2
- [x] Two new projects (with and without a collection) pass their own lint, tests and gallery check
- [x] Review with owner

### Phase 3: The way in
- [x] T9: `check-character` says if it's ready
- [x] T10: `docs/`, the guide and a shorter README
- [x] T11: CI, boundaries, the last sweep and a try in the browser

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-fork-kit.md` checked; $0.00 spent
- [x] Owner review; then the V2 launch plan

## Dependency graph

```
T1 ──→ T2 ──→ T3 ──→ T4 ──→ T6 ──→ T7 ──→ T10 ──→ T11
                     T5 ──→ T6 ──→ T8 ──→ T10
                                   T6 ──→ T9 ──→ T10
```

One branch, in order, one commit each.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A test loses its meaning when it moves to the robot | High | Names are compared with the baseline; each test that checked fraug's wording goes to `character/tests/` instead of being loosened |
| fraug's prompts or page change by accident | High | Golden prompts stay as they are; page state and the exported skill are compared with the baseline |
| `new-character` or `update` destroys work | High | Writes only into a new folder; `update` refuses uncommitted engine changes; tests for every refusal, on throwaway repos |
| Something private gets into a new project | High | Only files git tracks; a test puts a fake key and picture in the source and looks for them |
| The starter prompt makes poor pictures | Medium | It's built from the wording that works for fraug, minus the frog. Real quality needs paid tries: the guide says so, and the final report offers one |
| `update` runs old code while replacing it | Medium | All work is done in one git command; the check afterwards starts a new process |
| T2 is large (10 test files) | Medium | One mechanical change, done file by file, with the suite green at the end |

## Not in this plan

Pushing anything, creating GitHub repos, replacing `main`, and paid pictures.

## Open Questions

None. The four decisions are in the spec.
