# Implementation Plan: engine (one pipeline for any character)

Source spec: `spec/SPEC-engine.md` (approved 2026-12-15). Branch: `v2`.
Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

Turn `generate.run()` and the loose `budget`, `settings`, `library`, `prompt` and `fal_model`
modules into one package, `fraug.engine`, with one object (`Engine`) that adds items, previews
a run for free and runs it. The character is passed in, so any `character/` (the robot fixture
included) goes through the whole pipeline. Spending, prompts, files on disk and every surface's
answers stay exactly as they are.

Baseline on `v2` (`ba54745` + this plan): `make lint` clean, 254 passed, goldens byte-identical.

## Architecture Decisions

- **Move first, change second.** Phase 1 only moves files (`git mv`, imports rewritten) and
  splits `generate.py` without changing what any function does, so history follows the files
  and any test failure in Phase 2 is a real behavior change, not an import slip.
- **`preview` is the single place a run is decided.** `run` calls `preview`, reserves
  `preview.estimate_usd`, sends `preview.prompt/images/shape/tries` and saves. The `if/elif` over
  item kind lives once, in `preview`.
- **The reservation stays process-wide.** `_RUN_LOCK` and the reserved total are module state in
  `fraug.engine`, shared by every `Engine` in the process (bake-off builds one per candidate
  model; batch runs several workers on one). Same code as today, new home.
- **The page's `App` keeps its constructor.** It builds its `Engine` from the arguments it
  already takes, with `call_model` (or a fal factory) as the model. The page and MCP test fixtures
  don't change shape, so their 100+ tests prove the switch didn't change behavior.
- **`generate.run` lives on as a thin wrapper for exactly one phase.** It calls `Engine` so the
  surfaces keep working while they're switched one by one (T5, T6); T6 deletes it. Nothing
  outside the branch ever sees it.
- **`kind_of` goes to `sources`.** "Collection, NFT or upload" is a `Subject` kind; the engine and
  `prescreen` both ask `sources.kind_of(meta, character)`.
- **A baseline is recorded before any change.** The page's redo-prompt view for the three local
  items made during the sources checkpoint is saved (job temp folder, not committed) and compared
  at the end. Free, read-only.

## Task List

### Phase 1: Move (no behavior change)
- [x] T1: `fraug.engine` package; `budget`, `settings`, `library`, `prompt` (→ `prompts`) moved in
- [x] T2: `generate.py` split: `engine/model.py`, `engine/config.py`, `fal_model` → `engine/fal.py`; `paid_images` dropped

### Checkpoint 1
- [x] `make lint test`, goldens; test names diff shows only `test_paid_images_is_capped_and_logged` gone
- [x] `make check-init` Ready; `python -m fraug.engine.settings --help` works; `make run` page loads

### Phase 2: The Engine
- [x] T3: `Engine`, `Job`, `Preview`, `RunResult`; `preview` + `run`; `sources.kind_of`; `generate.run` wraps it
- [x] T4: `Library.add_subject`, `Engine.add` / `add_meme`; `add_nft` / `add_skin_image` removed

### Checkpoint 2
- [x] Robot character makes a pfp and a meme end to end (fake model); preview == sent for every job kind
- [x] Review with owner (owner asked to run to the finish; moved on to the surfaces spec 2026-12-15)

### Phase 3: Surfaces use the Engine
- [x] T5: the page and MCP run through `Engine` (`fraugify`, redo, prompt view, add)
- [x] T6: batch, bake-off and prescreen too; `generate.py` deleted; `test_generate` → `test_engine`; import boundary test; README/Makefile

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-engine.md` checked
- [x] Real run: `make check-init` Ready, page loads, the three prompt views equal the baseline, spend $0.00; no paid click
- [x] Owner review (moved on to the surfaces spec, 2026-12-15); next module spec: `surfaces`

## Dependency graph

```
T1 (package, moves) ─→ T2 (split generate, fal, drop paid_images)
                            │
                            ▼
                       T3 (Engine: preview/run, kind_of) ─→ T4 (add_subject, Engine.add)
                                                                │
                                              ┌─────────────────┴─────────────┐
                                              ▼                               ▼
                                    T5 (page, MCP)                 T6 (batch, bake-off, prescreen,
                                              └──────────────→      delete generate.py, docs)
```

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A spending change slips in during the move (reservation, ledger line, paid-on-save-failure) | High | Phase 1 is moves only; `test_budget` and the run tests move unchanged; T3 adds a two-engines-one-cap test; Boundaries say ask first |
| A prompt changes wording or image order | High | Goldens every task; T3's preview-equals-sent test covers all five job kinds; Checkpoint 3 compares real prompt views with the baseline |
| Import rewrite across ~20 files breaks something only the real page hits (lazy imports inside functions) | Med | grep for every old module path after T1/T2 (src, tests, Makefile, README, .github); Checkpoint 1 starts the real page and `make check-init` |
| Tests silently lost in the `test_generate` → `test_engine` move | Med | Name diff, as in sources T8; the only allowed loss is the `paid_images` test |
| The fal factory gets called at page start (needs the key early) | Low | T3 test: the factory isn't called until the first paid run |
| Bake-off breaks unnoticed (no tests reach it) | Low | T6 adds an import/smoke test that builds its engines with a fake model; no paid run |

## Open Questions

None. The owner's decisions are in the spec.
