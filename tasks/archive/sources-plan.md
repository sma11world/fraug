# Implementation Plan: sources (where a figure comes from)

Source spec: `spec/SPEC-sources.md` (approved 2026-12-14). Branch: `v2`. Tasks: `tasks/todo.md`.
Previous module's plan: `tasks/archive/pack-format-plan.md` (done).

## Overview

Replace `nft.py` and `registry.py` with a `fraug/sources/` package. Each collection becomes one
folder, `character/collections/<slug>/`, whose `collection.toml` gains a `[source]` table, and
`collections/*.json` and the hard-coded `POLICY_ID` go away. Every figure becomes one `Subject`
value, drawn with its own collection's rules. Chain access stays read-only, nothing spends, and
the 50 golden prompts stay byte-identical.

Baseline on `v2`: `make lint` clean, `make test` 232 passed. `test_nft.py` has 16 tests and
`test_registry.py` 18 (34 total); all 34 must still exist, moved, at the end.

## Architecture Decisions

- **Move, then change.** `nft.py` and `registry.py` are `git mv`'d into `fraug/sources/` first,
  with only their imports updated, so history follows them and the move is reviewable on its own.
  Behavior changes come in later tasks.
- **The registry reads `character/`.** `load_all` returns the character's collections, with the
  `[source]` facts; `Entry` is replaced by `CollectionRules` (+ `source`). Collection membership
  (`in_collection`, `known_policies`) comes from the character, so `POLICY_ID` has nothing left to do.
- **Gallery paths move to `gallery.py`, unchanged.** `Entry.gallery_dir/picks_dir/skins_dir`, and
  the copy of that logic in `server._outputs`, become one function, `gallery.paths(slug, root)`.
  The first collection keeps its top-level paths through one temporary rule: "the default
  collection uses the top-level folders". The `gallery` module deletes that rule when it moves the
  files. Until then, it's the only place the special case exists.
- **The cache moves.** `data/nft/` → `data/sources/<slug>/` for every collection, the first
  included (it re-downloads itself; no migration code). Batch's pilot file moves with it
  (`data/sources/<slug>/traits-all.json`).
- **`Subject` comes after the registry.** The lookups wrap the existing `cardano.Collection`;
  callers switch over in one task, after which `generate.skin_source` is `rules_for` plus `kind`.
- **One commit per task** on `v2`, each after `make lint test` passes.

## Dependency Graph

```
T1 [source] in character ──┐
T2 move nft/registry into sources/ (imports only) ──┤
                                                    ├── T3 gallery.paths (one place for paths)
                                                    │        │
                                                    └────────┴── T4 registry reads character/; collections/ and POLICY_ID gone
                                                                     │
                                                                     ├── T5 add-collection writes collection.toml
                                                                     └── T6 Subject + lookups + rules_for
                                                                              │
                                                                              └── T7 callers use Subject; caches move
                                                                                       │
                                                                                       └── T8 tests consolidated; docs
```

## Task List

### Phase 1: Foundation (no behavior change)
- [x] T1: `[source]` in `collection.toml`
- [x] T2: Move `nft.py` and `registry.py` into `fraug/sources/`
- [x] T3: Gallery paths in one place

### Checkpoint 1
- [x] `make lint test` green; goldens byte-identical; the page loads (no paid click)

### Phase 2: Collections live in `character/`
- [x] T4: The registry reads `character/`; `collections/` and `POLICY_ID` removed
- [x] T5: `make add-collection` writes the collection folder

### Checkpoint 2
- [x] `make collections`, `make use-collection`, and a faked `make add-collection` all work
- [x] Review with owner ("go", 2026-12-14)

### Phase 3: One Subject for every figure
- [x] T6: `Subject`, the lookups and `rules_for`
- [x] T7: Callers use `Subject`; caches move to `data/sources/<slug>/`
- [x] T8: Tests consolidated into `test_sources.py`; README and Makefile updated

### Checkpoint 3: Complete
- [x] Every success criterion in `spec/SPEC-sources.md` checked
- [x] `make run`: add an NFT by fingerprint and a random one (free lookups), upload a picture;
      no paid click
- [x] Owner review (approved 2026-12-15); next module spec: `engine`

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| The first collection's top-level gallery paths break when `legacy_paths` goes | High: approvals written to the wrong folder, CI fails | T3 puts all path logic in one function with its own tests (current paths for both kinds of collection) before T4 removes `Entry` |
| A moved V1 test is lost | Med | Count before and after (34); T8 lists each old test's new name |
| `make add-collection` writes a `collection.toml` that doesn't validate | Med | It writes through `save_collection`, which validates first; T5 tests run `check_character` on the result |
| Rules for other collections change the first collection's prompts | High | Goldens run in every task; the first collection's subjects use its own rules, which are the ones in force today |
| Settings point at a slug that's not in `character/` | Low | Same error message as V1, naming `make collections` |
| Local caches in `data/nft/` are left behind | Low | Harmless (gitignored); T8's README note says it can be deleted |

## Open Questions

None.
