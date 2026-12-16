# Tasks: pack-format

Spec: `spec/SPEC-pack-format.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint test` green, then one commit.

## Phase 1: Foundation

## Task 1: Record V1 golden prompts

**Description:** Before anything moves, record what V1 sends to the model for a fixed set of
inputs, and add a test that compares the current output with it.

**Acceptance criteria:**
- [x] `tests/golden/prompts.json` holds inputs and V1 outputs for: every trait with a rule; a dropped trait (`Ear Tag`, `Earring`); no traits; `Rat` with three seeds that pick each of the 3 variants; sources `collection`, `nft`, `upload`; 1 and 3 references; with and without a note; meme, meme chosen, refine
- [x] `tests/test_golden_prompts.py` passes on unchanged V1 code
- [x] How to re-record is written at the top of the test (only for approved wording changes)

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_golden_prompts.py`
- [x] `make lint test`

**Dependencies:** None
**Files:** `tests/golden/prompts.json`, `tests/golden/record.py`, `tests/test_golden_prompts.py`
**Scope:** S

## Task 2: `fraug.character` loader and the `robot` fixture

**Description:** The `Character` and `CollectionRules` dataclasses, `load_character`, the
default meme/refine templates, and `CollectionRules.kept_traits/trait_rules/variant_rules`,
developed against a minimal non-frog fixture.

**Acceptance criteria:**
- [x] `load_character(tests/fixtures/characters/robot)` returns a `Character` with read-only mappings and all four templates (defaults filled in)
- [x] The three rule methods match V1's behavior on the same data (whole words, plurals, exact names, stable variant pick)
- [x] Nothing in `src/` uses the module yet

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_character.py`
- [x] `make lint test`

**Dependencies:** None
**Files:** `src/fraug/character.py`, `tests/test_character.py`, `tests/fixtures/characters/robot/*`
**Scope:** M

## Task 3: Validation rules, broken fixtures and the `check` command

**Description:** `check_character` with every refusal rule in the spec, reporting all problems
as `file: key: what is wrong`; `python -m fraug.character check <dir>`; `make check-character`.

**Acceptance criteria:**
- [x] One broken fixture per refusal rule, each message naming the file and key
- [x] A fixture with several faults reports all of them
- [x] `check` prints `<dir> OK` and exits 0, or lists problems and exits 1

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_character.py`
- [x] `.venv/bin/python -m fraug.character check tests/fixtures/characters/robot`

**Dependencies:** T2
**Files:** `src/fraug/character.py`, `tests/test_character.py`, `Makefile`
**Note:** broken cases are made in the test by copying `robot` and breaking one thing (19 cases), instead of 19 folders on disk.
**Scope:** M

## Task 4: `save_collection` with `tomli-w`

**Description:** Add `tomli-w` to the dependencies and write `collection.toml` atomically, only
after it validates.

**Acceptance criteria:**
- [x] Save then load gives back equal `CollectionRules`
- [x] An invalid collection raises and leaves the existing file untouched
- [x] `tomli-w` is in `pyproject.toml` dependencies; no other new dependency

**Verification:**
- [x] `.venv/bin/pip install -e '.[dev]'` then `.venv/bin/pytest -q tests/test_character.py`
- [x] `make lint test`

**Dependencies:** T3
**Files:** `src/fraug/character.py`, `tests/test_character.py`, `pyproject.toml`
**Scope:** S

## Checkpoint 1
- [x] `make lint test` green; app behavior unchanged
- [x] Review with owner (owner moved on to `sources`, 2026-12-14)

## Phase 2: fraug becomes data

## Task 5: Write fraug's `character/` and prove it equals V1

**Description:** Generate `character/character.toml`, `prompts.toml`, `rules.toml` and
`collections/e97a1fdf/collection.toml` from the V1 constants (script in the scratchpad);
`git mv refs/fraug-original.png character/refs/`. An equivalence test compares the loaded
character with `playbook.py`/`prompt.py`.

**Acceptance criteria:**
- [x] `make check-character` prints `character OK`
- [x] Equivalence test: general rules, reasons (in order), every trait rule (including the color heads), dropped words and names, Rat variants and all four templates equal V1's strings
- [x] `SKIN_COLOR_HEADS` appear as plain `[traits]` entries

**Verification:**
- [x] `make check-character`
- [x] `.venv/bin/pytest -q tests/test_character.py` and `make lint test`

**Dependencies:** T3
**Files:** `character/**`, `tests/test_character.py`, `refs/fraug-original.png` (moved), `config.json` (path only)
**Scope:** M

## Task 6: Prompt builders read the character

**Description:** `build_mutation_prompt`, `build_prompt` and `build_refine_prompt` take a
`Character` (and a `CollectionRules` for PFPs); all character text leaves `prompt.py`. Update
the callers in `generate.py` and `server.py` and the golden and prompt tests.

**Acceptance criteria:**
- [x] Every golden prompt is byte-identical (the golden data is unchanged; only the test's call site is updated)
- [x] `prompt.py` has no `frog`/`clay` and no rule text
- [x] The `robot` fixture builds PFP, meme and refine prompts with no frog wording

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_golden_prompts.py tests/test_prompt.py`
- [x] `make lint test`

**Dependencies:** T1, T5
**Files:** `src/fraug/prompt.py`, `src/fraug/generate.py`, `src/fraug/server.py`, `tests/test_prompt.py`, `tests/test_golden_prompts.py`
**Scope:** M

## Task 7: References come from the character

**Description:** `Config.load` takes the character's references; `refs/mine/` moves to
`character/refs/mine/`; `config.json` drops `references`; one shared test fixture builds a
temporary character for the tests that make temporary references.

**Acceptance criteria:**
- [x] Your own pictures in `character/refs/mine/` still replace the shared reference (existing test, new path)
- [x] `config.json` has no `references`; `.gitignore` covers `character/refs/mine/`; `refs/` is gone
- [x] `test_generate`, `test_server`, `test_mcp_server`, `test_registry`, `test_smoke` pass with only setup changes

**Verification:**
- [x] `make lint test`
- [x] `make run` starts and the page loads (no paid click): checked after `make init` (2026-12-14). `/`, `/traits`, `/api/state`, `/api/review`, `/api/traits` all 200; the page's redo chips match `character/rules.toml`; no spend. The redo prompt view needs an existing SKIN (none yet; covered by test_server)

**Dependencies:** T5
**Files:** `src/fraug/generate.py`, `config.json`, `.gitignore`, `tests/conftest.py`, `tests/test_generate.py` (+ setup lines in `test_server`, `test_mcp_server`, `test_registry`, `test_smoke`)
**Scope:** M (test setup lines in several files)

## Checkpoint 2
- [x] Goldens byte-identical; `make check-character` OK; `make check-init` unchanged
- [x] Review with owner (owner moved on to `sources`, 2026-12-14)

## Phase 3: playbook.py goes

## Task 8: Consumers read the character

**Description:** `prescreen` (rules, reasons), `server` (reasons), `batch` (trouble traits =
`collection.traits.keys()`), `rules_report` (wording points to `character/`) read the loaded
character.

**Acceptance criteria:**
- [x] No `src/` module imports `fraug.playbook` except `skill_export`
- [x] Their existing tests pass unchanged apart from imports

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_prescreen.py tests/test_server.py tests/test_batch.py tests/test_rules_report.py`
- [x] `make lint test`

**Dependencies:** T6
**Files:** `src/fraug/prescreen.py`, `src/fraug/server.py`, `src/fraug/batch.py`, `src/fraug/rules_report.py`
**Scope:** M

## Task 9: Skill export from the character; delete `playbook.py`

**Description:** `skill_export` builds `rules.md` and copies the reference image from the
character. Delete `playbook.py` and the equivalence test.

**Acceptance criteria:**
- [x] `src/fraug/playbook.py` is gone; nothing imports it
- [x] `make skill DEST=<scratch>` differs from the current export only in the "Generated from" line
- [x] `test_skill_export` passes (imports changed only)

**Verification:**
- [x] `make skill DEST=/private/tmp/claude-501/s/803214180820/scratchpad/skill-out` then `diff -r` against an export made just before the change (the published `fraug-skin` is already behind main)
- [x] `make lint test`

**Dependencies:** T7, T8
**Files:** `src/fraug/skill_export.py`, `src/fraug/playbook.py` (deleted), `tests/test_skill_export.py`, `tests/test_character.py`, `Makefile` (comment)
**Scope:** M

## Task 10: No character text in code

**Description:** A test fails if `src/fraug/**/*.py` contains `frog` or `clay`. `mcp_server`
tool text is built from `character.toml` (`note_example = "more frog"`; no "no hood").

**Acceptance criteria:**
- [x] The test passes; `fraug` is allowed
- [x] MCP `init` text and tool descriptions show the character's description
- [x] `test_mcp_server` passes

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_no_character_in_code.py tests/test_mcp_server.py`
- [x] `make lint test`

**Dependencies:** T9
**Files:** `src/fraug/mcp_server.py`, `tests/test_no_character_in_code.py`, `character/character.toml` (`note_example = "more frog"`), `src/fraug/character.py`
**Scope:** S

## Checkpoint 3: Complete
- [x] Every success criterion in the spec checked
- [x] Skill export diff reviewed
- [x] Owner review; then the next module spec: `sources` (2026-12-14)
