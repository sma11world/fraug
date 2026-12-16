# Implementation Plan: gallery (one folder per collection, and no SKIN lost)

Source spec: `spec/SPEC-gallery.md` (approved 2026-12-15, all recommendations taken).
Branch: `v2`. Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

Build the proof first, then use it. The "nothing is lost" check comes before the move, so the move
of 3,142 files is verified by the same code CI will run. Then one `Gallery` class owns publishing,
the page asks before replacing, and the shared gallery becomes visible.

Baseline on `v2` (`3838e1c` + this plan): `make lint` clean, 389 passed, `gallery OK`, goldens
byte-identical. `main` and `v2` hold the same 3,142 SKINs.

## Architecture Decisions

- **The check before the move (T2, then T3).** `--against main` must report nothing lost and
  nothing changed, both on the staged move and after the commit.
- **It compares sets of SKINs, not diffs.** `git ls-tree` gives fingerprint → blob for the old
  version and `git ls-files -s` for the new one. Reading the index covers a staged change before
  it's committed, and equals the commit in CI. A branch behind `main` is compared with their
  common ancestor; with no shared history, with `main` itself.
- **The move is one commit that changes no picture.** Code, files, tests and CI switch together,
  because any split would leave a commit where the gallery can't be found. `paths()` is already
  the only place that knows the layout, so the code part is small.
- **The published folder comes from the repo being worked in, not from the loaded character.**
  Many page tests load the real `character/` with a temporary library. If the gallery were found
  through the character, those tests would publish into the real one. `Desk` keeps deriving it
  from the library's parent folder, as it does today.
- **Tests must stay fast.** The images move into `character/`, which the suite copies in five
  places and reads in full twice to prove it's unchanged. The copies will leave the images out,
  and the guard will use size and time for pictures and bytes for text.
- **Ask the gallery before locking the item.** `desk.approve` checks first, then approves in the
  library, then publishes. A refusal leaves both sides as they were.
- **One entry at a time.** `Gallery` changes a single picks entry under a lock and never rebuilds
  the file from the library. That is what fixes unlock and protects other people's entries.
- **`replace` is sent only by the Replace it button.** A plain approve can't replace by accident.

## Task List

### Phase 1: Proof, then the move
- [x] T1: `fraug/gallery/` package; the new file checks
- [x] T2: `check-gallery --against`: nothing is lost; CI uses it
- [x] T3: every collection in its own folder (the 3,142 files move)
- [x] T4: docs, chat and skill text name the new paths

### Checkpoint 1
- [x] Lint, tests, goldens; `--against main` clean; real page and `/teach` references work; $0.00
- [x] Review with owner (accepted 2026-12-15)

### Phase 2: Publishing
- [x] T5: `Gallery` publishes; `desk.py` lets go of paths and picks; unlock keeps the entry
- [x] T6: approving over a SKIN made elsewhere asks first
- [x] T7: `fraug gallery` publishes from the library

### Checkpoint 2
- [x] Lint, tests, goldens; the three problems in the spec each have a passing test
- [x] Review with owner (accepted 2026-12-15)

### Phase 3: Seeing it
- [x] T8: Approved shows the shared gallery
- [x] T9: "Already in the gallery" before you pay
- [x] T10: boundaries, README and the last sweep

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-gallery.md` checked
- [x] Real run: $0.00 spent, nothing in the gallery changed
- [x] Owner review (accepted 2026-12-15); then the `skill` spec

## Dependency graph

```
T1 ──→ T2 ──→ T3 ──→ T4
              T3 ──→ T5 ──→ T6
                     T5 ──→ T7
                     T5 ──→ T8 ──→ T9
       T4, T6, T7, T9 ──→ T10
```

One branch, in order, one commit each.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A picture is lost or changed in the move | High | T2 first; compare all 3,142 blobs while staged, again after the commit; `git mv` only |
| A test publishes into the real gallery | High | The published folder comes from the library's parent; the guard fails the suite if `character/` changes |
| The no-delete check is wrong in a way that passes | High | Tests that must fail: a delete, a rename onto another fingerprint, a SKIN moved to another collection |
| CI differs from a local run (merge commits, shallow clones) | Medium | Tests on throwaway repos with a merge commit and with no shared history; a missing `main` is a plain error, never a pass |
| The suite gets slow with 148 MB under `character/` | Medium | See above; T3's criterion is the suite within 3 s of today's 11.5 s |
| The Approved view is heavy with 3,142 pictures | Medium | Pages of 60, loaded while scrolling; `/api/gallery` takes `offset` and `limit` |
| An older `library/` or `collection/` uses the old folders | Low | Both are local; `fraug gallery` only reads the library. README says the old `collection/skins/*.png` can be moved or deleted |

## Not in this plan

Merging to `main` or pushing. Until V2 replaces `main`, the public gallery and its links stay as
they are.

## Open Questions

None. The four decisions are in the spec.
