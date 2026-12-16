# Tasks: engine

Spec: `spec/SPEC-engine.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint test` green (goldens byte-identical), then one commit. No paid call, ever.

## Before T1: baseline (free)

- [x] With the page running, save the redo-prompt view (`/api/memes/<id>/prompt`) of the three
      local items from the sources checkpoint to the job temp folder. Stop the page.

## Phase 1: Move (no behavior change)

## Task 1: the `fraug.engine` package

**Description:** Create `src/fraug/engine/` and `git mv` into it `budget.py`, `settings.py`,
`library.py` and `prompt.py` (as `prompts.py`). Rewrite every import (src, tests, lazy imports
inside functions) and the Makefile's `python -m fraug.settings` → `fraug.engine.settings`.
Nothing else changes.

**Acceptance criteria:**
- [x] The four files live in `src/fraug/engine/`; `git log --follow` shows their history
- [x] No reference to `fraug.budget`, `fraug.settings`, `fraug.library` or `fraug.prompt` left in src, tests, Makefile, README, `.github`
- [x] `test_no_character_in_code` still scans the moved files (it globs `src/fraug/**`)

**Verification:**
- [x] `make lint test`; `make check-init` Ready; `.venv/bin/python -m fraug.engine.settings --help` prints usage (never `make init`: it rewrites settings)

**Dependencies:** None
**Files:** `src/fraug/engine/{__init__,budget,settings,library,prompts}.py`, importers (mechanical: server, mcp_server, batch, bakeoff, generate, prescreen, rules_report, skill_export, sources/registry, ~8 tests), `Makefile`
**Scope:** M (many files, one mechanical change)

## Task 2: split `generate.py`; fal moves; `paid_images` dropped

**Description:** `ModelResult` and `CallModel` (renamed `ImageModel`, old name kept as an alias
until T6) go to `engine/model.py`; `Config` and `own_references` to `engine/config.py`.
`git mv fal_model.py engine/fal.py`, importing from `engine.model`. Delete `paid_images` and
`test_paid_images_is_capped_and_logged`. `generate.py` keeps `run`, `skin_prompt`,
`skin_source`, the reservation and the errors, importing the rest.

**Acceptance criteria:**
- [x] `engine/fal.py` imports only `engine.model` from the engine; nothing in `engine/` imports `fal` at module level
- [x] `paid_images` gone from src and tests; no other test removed (name diff)
- [x] No reference to `fraug.fal_model` left anywhere

**Verification:**
- [x] `make lint test`; test-name diff against `ba54745` shows exactly one removal

**Dependencies:** T1
**Files:** `src/fraug/generate.py`, `src/fraug/engine/{model,config,fal}.py`, `src/fraug/{server,batch,bakeoff}.py` (imports), `tests/test_generate.py`
**Scope:** M
**Note:** `Config.load` still falls back to `load_default()` when no character is given; T3 removes that (`Engine.load` passes the character).

## Checkpoint 1
- [x] `make lint test`, goldens byte-identical
- [x] `make check-init` Ready; `make run` page loads (then stopped); no paid click. Also: the three prompt views equal the baseline; 5 free endpoints 200; spend $0.00

## Phase 2: The Engine

## Task 3: `Engine.preview` and `Engine.run`

**Description:** In `engine/__init__.py`: `Mode`, `Job`, `Preview`, `RunResult`, `Locked`,
`CapReached`, the process-wide reservation, and `Engine(character, config, library, ledger,
model)` with `preview(job)` (the kind/refine/look/edited-prompt logic from `generate.run`, using
the injected character) and `run(job)` (reserve, call, ledger, staging save: today's code).
`Engine.load(root)`. `skin_source` → `sources.kind_of(meta, character)`. `generate.run` and
`skin_prompt` become thin wrappers over an `Engine` built from `load_default()`.

**Acceptance criteria:**
- [x] Nothing in `src/fraug/engine/` calls `load_default()`
- [x] For pfp, pfp with edited prompt, meme, meme with a look, and refine: `preview(job)` equals what the fake model receives (prompt, image order, shape, tries)
- [x] `preview` writes nothing and logs nothing; two engines in one process share one cap; the model factory isn't called before the first paid run
- [x] The robot fixture makes a pfp and a meme; neither prompt mentions fraug/frog; a character with no meme templates still makes a meme

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_engine.py tests/test_generate.py tests/test_golden_prompts.py`; `make lint test`

**Dependencies:** T2
**Files:** `src/fraug/engine/__init__.py`, `src/fraug/generate.py`, `src/fraug/sources/__init__.py`, `src/fraug/prescreen.py`, `tests/test_engine.py` (new)
**Scope:** M
**Notes:** `Locked` moved into `engine/library.py` (the library raised it by importing `fraug.generate`). `Preview` also carries `note` and `look` (what's saved next to the tries). `preview` works on approved items; `run` refuses them. `Engine` takes `model=` or `make_model=`. All recorded in the spec.

## Task 4: one way to add an item

**Description:** `Library.add_subject(subject, *, today)` writes the same `item.json` as
`add_nft` (collection/nft) and `add_skin_image` (upload) did; both are removed. `Engine.add` and
`Engine.add_meme`. `server.add_nft`, `server.add_skin_image` and batch call `add_subject` via
`sources.upload` / `sources.nft`.

**Acceptance criteria:**
- [x] `item.json` and the item id are byte-identical to before for an NFT and an upload (test compares)
- [x] Uploads still refuse non-images with the same message
- [x] The library tests keep their names (they now call `add_subject`)

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_library.py tests/test_server.py tests/test_batch.py`; `make lint test`

**Dependencies:** T3
**Files:** `src/fraug/engine/{library,__init__}.py`, `src/fraug/server.py`, `src/fraug/batch.py`, `tests/test_library.py`
**Scope:** M
**Notes:** uploads have no fingerprint, so `add_subject` takes their `filename` (the item id is `<date>-skin-<file>`, as before). Tests add NFTs through one `conftest.add_nft` helper that builds the Subject.

## Checkpoint 2
- [x] `make lint test`, goldens
- [x] Robot pfp + meme end to end; preview == sent for every job kind
- [x] Review with owner (owner asked to run to the finish; moved on to the surfaces spec 2026-12-15)

## Phase 3: Surfaces use the Engine

## Task 5: the page and MCP

**Description:** `App` builds one `Engine` from its existing constructor arguments
(`call_model` or a fal factory as the model) and exposes it. `fraugify`, `_redo_one`, the prompt
view, `add_nft` and `add_skin_image` go through `engine.preview/run/add`. MCP `Tools._run` and
`main` likewise. Error mapping (409, 404, 400, 402, 502 and the MCP `ToolError` texts) unchanged.

**Acceptance criteria:**
- [x] `server.py` and `mcp_server.py` import only `fraug.engine` (the package) from the engine
- [x] The prompt view's "next" text comes from `engine.preview`
- [x] All page and MCP tests pass unchanged (fixtures included)

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_server.py tests/test_mcp_server.py tests/test_page.py`; `make lint test`

**Dependencies:** T4
**Files:** `src/fraug/server.py`, `src/fraug/mcp_server.py`, `src/fraug/engine/__init__.py` (re-exports)
**Scope:** M
**Notes:** `App` also takes `engine=` (main builds it with `Engine.load`); its old arguments still work, so no test changed. `engine.fal_for(config)` is the one lazy fal setup. The engine package re-exports what surfaces need (`read_spend`, `estimated_balance`, `save_balance`, `KEYS_URL`, `setup_status`).

## Task 6: batch, bake-off, prescreen; `generate.py` gone

**Description:** Batch and bake-off build engines (`Engine.load`, or with a model per bake-off
candidate) and run `Job`s; prescreen uses `sources.kind_of` and the engine package. Delete
`generate.py` and the `CallModel` alias. `git mv tests/test_generate.py tests/test_engine.py`,
merging T3's new tests in. Add the import-boundary test. README and Makefile name the new paths.

**Acceptance criteria:**
- [x] `src/fraug/generate.py` gone; no reference to `fraug.generate` anywhere
- [x] Boundary test: `server`, `mcp_server`, `batch`, `bakeoff` import only `fraug.engine`; a bake-off smoke test builds its engines with a fake model
- [x] Test-name diff against `ba54745`: every test kept except `test_paid_images_is_capped_and_logged`

**Verification:**
- [x] `make lint test`; `.venv/bin/python -m fraug.batch --help` prints usage (never `make batch`: it spends)

**Dependencies:** T5
**Files:** `src/fraug/{batch,bakeoff,prescreen}.py`, `src/fraug/generate.py` (deleted), `tests/test_engine.py`, `tests/test_boundaries.py` (new), `README.md`
**Scope:** M
**Notes:** batch functions take `engine=` (and `tries=`) instead of library/config/ledger/model; bake-off gained `engine_for(candidate, ...)` so a test can build its engines with a fake. The old run tests call one local helper with the V1 call shape that runs an `Engine`, so their bodies are unchanged. README needed no change (it never named these files).

## Checkpoint 3
- [x] Every success criterion in `spec/SPEC-engine.md` checked
- [x] Real run: `make check-init` Ready; page loads (5 free endpoints 200, no errors in its log); the three prompt views equal the baseline; spend $0.00; no paid click. Found: `python -m fraug.engine.settings` warned it was loaded twice; fixed with `engine/__main__.py` (`python -m fraug.engine init|check`)
- [x] Owner review (moved on to the surfaces spec, 2026-12-15); next module spec: `surfaces`
