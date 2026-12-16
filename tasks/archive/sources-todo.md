# Tasks: sources

Spec: `spec/SPEC-sources.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint test` green (goldens byte-identical), then one commit.

## Phase 1: Foundation

## Task 1: `[source]` in `collection.toml`

**Description:** `CollectionRules.source` (`Source`: `chain`, `assets`, `added`), required in
every `collection.toml`, validated, loaded and round-tripped by `save_collection`. The first
collection gets the facts from `collections/e97a1fdf.json`; the robot fixture gets its own.

**Acceptance criteria:**
- [x] `make check-character` OK; `[source]` says cardano, 3332 assets, added 2026-12-09
- [x] Refused, naming file and key: missing `[source]`, unknown `chain`, `assets` < 1, `added` not a date, unknown key in it
- [x] `save_collection` round-trips `source`

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_character.py`; `make check-character`; `make lint test`

**Dependencies:** None
**Files:** `src/fraug/character.py`, `character/collections/e97a1fdf/collection.toml`, `tests/fixtures/characters/robot/collections/abcdef01/collection.toml`, `tests/test_character.py`
**Scope:** S

## Task 2: Move `nft.py` and `registry.py` into `fraug/sources/`

**Description:** `git mv src/fraug/nft.py src/fraug/sources/cardano.py` and
`src/fraug/registry.py → src/fraug/sources/registry.py`; update every import and the Makefile's
module paths. No behavior change.

**Acceptance criteria:**
- [x] No `fraug.nft` or `fraug.registry` import left in `src/` or `tests/`
- [x] `make collections`, `make add-collection` (no arguments, no terminal: says how to run it) behave as before
- [x] Test count unchanged (238 after T1)

**Verification:**
- [x] `make lint test`; `git log --follow src/fraug/sources/cardano.py` shows nft.py's history

**Dependencies:** None
**Files:** `src/fraug/sources/{__init__,cardano,registry}.py`, `Makefile`, imports in `server`, `batch`, `gallery`, `generate`, `mcp_server`, `settings` and their tests (mechanical)
**Scope:** M (many files, one-line changes)

## Task 3: Gallery paths in one place

**Description:** `gallery.paths(slug, root, *, top_level)` gives (approved PNGs, gallery WebPs,
picks folder) for a collection. `Entry`'s path methods and `server._outputs` call it. The first
collection still uses the top-level folders.

**Acceptance criteria:**
- [x] Tests pin today's paths for the first collection (`gallery/`, `picks/`, `collection/skins/`) and for another (`gallery/<slug>/`, …)
- [x] `server._outputs` has no path logic of its own
- [x] `test_server` and `test_gallery` pass unchanged

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_gallery.py tests/test_server.py`; `make lint test`

**Dependencies:** T2
**Files:** `src/fraug/gallery.py`, `src/fraug/sources/registry.py`, `src/fraug/server.py`, `tests/test_gallery.py`
**Scope:** S

## Checkpoint 1
- [x] `make lint test` green (240); goldens byte-identical; `make run` page loads, 6 free endpoints 200, no paid click; `make check-gallery` OK

## Phase 2: Collections live in `character/`

## Task 4: The registry reads `character/`; `collections/` and `POLICY_ID` removed

**Description:** `load_all`, `active`, `set_active`, `registered_policies`, `known_policies` and
`in_collection` read the character's collections and `data/settings.json`. `Entry` becomes
`CollectionRules` + `source`. The first collection is top-level because it's the default
(T3's rule). Delete `collections/` and `POLICY_ID`. `mcp_server`'s fallback uses the active
collection.

**Acceptance criteria:**
- [x] `collections/` and `POLICY_ID` gone; `legacy_paths` appears nowhere
- [x] Active collection: settings slug wins, else `default_collection`; unknown slug says to run `make collections`
- [x] `make collections` prints the first collection as active, with its asset count

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_registry.py tests/test_nft.py tests/test_server.py tests/test_mcp_server.py`; `make lint test`

**Dependencies:** T1, T3
**Files:** `src/fraug/sources/registry.py`, `src/fraug/sources/cardano.py`, `src/fraug/mcp_server.py`, `collections/` (deleted), `tests/test_registry.py`
**Scope:** M

## Task 5: `make add-collection` writes the collection folder

**Description:** The wizard's write step creates `character/collections/<slug>/collection.toml`
through `save_collection` (policy, `[source]`, the default's `figure`, `dropped_words`,
`dropped_traits`; no trait rules, no variants), the local index at
`data/sources/<slug>/index.json`, and `picks/<slug>/` as today. Every check and message is
unchanged; "Next:" names the new paths.

**Acceptance criteria:**
- [x] A faked scripted run (`POLICY=… YES=1`) writes a folder that `check_character` accepts, with no trait rules
- [x] A re-run after a failed write redoes it; nothing is registered until `collection.toml` is in place
- [x] Every V1 wizard refusal test passes

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_registry.py`; `make lint test`

**Dependencies:** T4
**Files:** `src/fraug/sources/registry.py`, `tests/test_registry.py`
**Scope:** S
**Note:** landed in one commit with T4: once the registry reads `character/`, the old write to `collections/*.json` would make collections nothing reads. Every collection's cache also moved to `data/sources/<slug>/` here (`Entry.cache_dir`), ahead of T7; batch's pilot file still moves in T7.

## Checkpoint 2
- [x] `make collections`, `make use-collection SLUG=e97a1fdf` (and an unknown slug refused), faked add (tests) all work; `make check-gallery`, `check-character`, `check-init` OK
- [x] Review with owner ("go", 2026-12-14)

## Phase 3: One Subject for every figure

## Task 6: `Subject`, the lookups and `rules_for`

**Description:** In `fraug/sources/__init__.py`: `Subject`, `nft()`, `random_nft()`, `upload()`,
`rules_for()`, `active_collection()`, built on `cardano.Collection` (network injected).

**Acceptance criteria:**
- [x] Fingerprint, unit hex, name hex, another policy's unit, random pick, upload: right `kind`, IDs, traits
- [x] Mapping metadata gives `"Key: Value"` traits
- [x] A test character with two collections: each subject gets its own rules; another NFT and an upload get the default's

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_sources.py`; `make lint test`

**Dependencies:** T4
**Files:** `src/fraug/sources/__init__.py`, `tests/test_sources.py`, `tests/fixtures/characters/` (a second collection for the test character, in a temp copy)
**Scope:** M

## Task 7: Callers use `Subject`; caches move to `data/sources/<slug>/`

**Description:** `server` (`/api/nfts`, `/api/skins`), `batch` (random picks; pilot file path),
`mcp_server` and `generate` (`skin_source` and the prompt's `collection` from `rules_for`) use
the sources API. Each collection's cache is `data/sources/<slug>/`.

**Acceptance criteria:**
- [x] A SKIN of a second collection is prompted with that collection's rules (test)
- [x] Goldens byte-identical
- [x] No `data/nft` path left in `src/`

**Verification:**
- [x] `make lint test`

**Dependencies:** T6
**Files:** `src/fraug/server.py`, `src/fraug/batch.py`, `src/fraug/mcp_server.py`, `src/fraug/generate.py`, `src/fraug/sources/registry.py`
**Scope:** M

## Task 8: Tests consolidated; README and Makefile updated

**Description:** Move `test_nft.py` and `test_registry.py` into `test_sources.py` (none dropped:
34 + the new ones). Update the README's "Add a collection" section and table of paths, and the
Makefile comments.

**Acceptance criteria:**
- [x] `test_nft.py`, `test_registry.py` gone; every old test name maps to one in `test_sources.py` (listed in the commit message)
- [x] README paths match what `make add-collection` writes; says `data/nft/` can be deleted
- [x] `make lint test` green

**Verification:**
- [x] `make lint test`; `grep -n "collections/\*.json\|data/nft\|legacy" README.md Makefile src -r` finds nothing

**Dependencies:** T7
**Files:** `tests/test_sources.py`, `tests/fake_chain.py` (new: the shared fake chain, so test_server and test_sources don't import each other), `tests/test_nft.py` (deleted), `tests/test_registry.py` (deleted), `README.md`
**Scope:** M

## Checkpoint 3: Complete
- [x] Every success criterion in the spec checked
- [x] `make run`: an NFT by fingerprint, a random one, an upload (free); no paid click. All 200; cache filled `data/sources/e97a1fdf/`; spend $0.00. Also the redo prompt view for a real SKIN (dropped traits left out, Rat variant, White Head rule)
- [x] Owner review (approved 2026-12-15); next module spec: `engine`
