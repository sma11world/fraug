# Tasks: surfaces

Spec: `spec/SPEC-surfaces.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint test` green (goldens byte-identical), then one commit. No paid call, ever.
Never run `make init`, `make batch` or `make bakeoff`; use `--help`.

## Before T1: baseline (free)

- [x] Save the test-name list at `d7dfeb8`, and `/api/state` from the real page (to compare the
      character block and the rest of the state later). Stop the page.

## Phase 1: Data and entry point

## Task 1: the pack's new keys

**Description:** `rules.toml` `[reasons]` entries become tables `{ label, fix }` (`Reason`);
`character.toml` gains optional `plain`, `accent` (CSS colour), `home` (URL) and
`[[quick_notes]]` (`label`, `text`). Loader, checker (`make check-character` names file and key
for each problem), fraug's files (values copied verbatim from today's page and chat text), the
robot fixture (its own). Callers of `character.reasons` use `.fix`.

**Acceptance criteria:**
- [x] fraug's labels, quick note text, `plain` and `accent` equal the strings in today's `index.html` / `mcp_server.py` (test reads both)
- [x] Refused with file and key: a reason without `fix`, an unknown key in a reason or quick note, `accent` that isn't a colour, `home` that isn't http(s)
- [x] Redo notes built from reasons are byte-identical (bulk-review and prescreen tests unchanged)

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_character.py tests/test_server.py tests/test_prescreen.py`; `make check-character`; `make lint test`

**Dependencies:** None
**Files:** `src/fraug/character.py`, `character/{character,rules}.toml`, `tests/fixtures/characters/robot/*.toml`, `tests/test_character.py`, `src/fraug/{server,prescreen}.py` (`.fix`)
**Scope:** M
**Notes:** reasons are TOML sub-tables (`[reasons.ears]` with `label`, `fix`): the same data as the spec's inline form, readable with long fixes. One `plain` serves page and chat, so chat now says "the original green fraug" (was "the plain green fraug"). The verbatim test skips itself once pre-move history is gone. pack-format spec documents the keys.

## Task 2: one command, `python -m fraug`

**Description:** `src/fraug/__main__.py` maps commands (`run`, `mcp`, `batch`, `bakeoff`,
`init`, `check-init`, `check-character`, `collections`, `add-collection`, `use-collection`,
`rules`, `prescreen`, `gallery`, `check-gallery`, `fingerprints`, `skill`) to today's modules
and passes the rest of the arguments through. `[project.scripts] fraug`. The Makefile calls
`$(PY) -m fraug <command>`. README's chat setup says `fraug mcp`.

**Acceptance criteria:**
- [x] `python -m fraug --help` lists every command with one line each; an unknown command says so and lists them
- [x] Every Makefile target goes through `python -m fraug`; a test checks each mapped module imports
- [x] `fraug` is installed by `make setup` (`pip install -e`)

**Verification:**
- [x] `make lint test`; `.venv/bin/python -m fraug --help`; `make -s check-init`, `make -s collections`, `make -s check-gallery` (free)

**Dependencies:** None
**Files:** `src/fraug/__main__.py`, `pyproject.toml`, `Makefile`, `README.md`, `tests/test_cli.py` (new)
**Scope:** S

## Checkpoint 1
- [x] `make lint test`, goldens; `make check-character` OK (fraug and `DIR=tests/fixtures/characters/robot`)
- [x] `.venv/bin/pip install -e .` puts `fraug` on the venv path; `fraug --help` works

## Phase 2: One Studio, one Desk, a thin page

## Task 3: the `surfaces` package (moves only)

**Description:** `git mv` `server.py` → `surfaces/page.py`, `mcp_server.py` → `surfaces/mcp.py`,
`batch.py`, `bakeoff.py` → `surfaces/`, `static/` → `surfaces/static/`. Imports, `ROOT` depth,
`package-data`, the `__main__` table. Nothing else.

**Acceptance criteria:**
- [x] No reference to `fraug.server`, `fraug.mcp_server`, `fraug.batch`, `fraug.bakeoff` left (src, tests, Makefile, README)
- [x] The page HTML loads from package resources (test)
- [x] `git log --follow` works for the moved files

**Verification:**
- [x] `make lint test`; `python -m fraug --help`

**Dependencies:** T2
**Files:** the moved files, `pyproject.toml`, `src/fraug/__main__.py`, tests' imports
**Scope:** M (mechanical)

## Task 4: `Studio`

**Description:** `surfaces/studio.py`: the actions from the spec's interface, taken from `App`
(`add_nft`, `add_skin_image` → `add_upload`, `add_meme`, `fraugify` → `make`, `prompt`,
`chosen_fraug`/`choose_fraug` → `look`/`choose_look`, `_approved_try` → `skin_image`, spend),
raising `NotFound`, `ValueError`, `Locked`, `CapReached`, `ModelFailed`, `ChainUnreachable`.
`App` holds a `Studio` and maps its errors to today's statuses; MCP `Tools` calls `Studio`
through `App` for now (T6 removes that).

**Acceptance criteria:**
- [x] `test_studio.py` covers every action and every error with a fake model and chain
- [x] `test_server` and `test_mcp_server` pass unchanged
- [x] No private `App` method is called from the MCP server

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_studio.py tests/test_server.py tests/test_mcp_server.py`; `make lint test`

**Dependencies:** T3
**Files:** `src/fraug/surfaces/{studio,page,mcp}.py`, `tests/test_studio.py`
**Scope:** M
**Notes:** the page maps Studio's errors once, in the request handler (`STATUS` table), so `App` methods just call Studio. `Studio.make(look=...)` defaults to the chosen look; the chat tools pass their own (the asset's SKIN or none). Side effect: a `ValueError` anywhere on the page is now a 400 with its message instead of a 500 "Server error".

## Task 5: `Desk`; the page only routes

**Description:** `surfaces/desk.py`: `Desk(studio, …)` with the review methods from `App`
unchanged (state, review, bulk review, restart, rerun-aside, redo pool, gallery, approve,
unlock, aside, picks, trait guide and picks, thumbnails, balance). `page.py` keeps routing,
the host and `X-Fraug` checks, static files and one `STATUS` table; `App` becomes the thin
holder of `studio` and `desk` the tests construct.

**Acceptance criteria:**
- [x] `page.py` imports nothing from `fraug.engine`, `fraug.sources` or the library (test)
- [x] `test_server` and `test_page` pass unchanged
- [x] `page.py` is under ~300 lines; no method in it touches files except the static page

**Verification:**
- [x] `make lint test`

**Dependencies:** T4
**Files:** `src/fraug/surfaces/{desk,page}.py`, `tests/test_boundaries.py`
**Scope:** M
**Notes:** `App(Desk)` adds the Studio actions in the page's words, so the tests that reach `app.picks_file` and friends run unchanged; the page is 337 lines (about 30 of them the route list). The balance check moved into `Desk.set_balance`.

## Checkpoint 2
- [x] `make lint test`, goldens; page and MCP tests unchanged (name diff)
- [x] Real page: loads, 5 free endpoints 200, prompt views equal the baseline, `/api/state` equal to the baseline, spend $0.00; stopped
- [x] Review with owner (held to the end; approved 2026-12-15)

## Phase 3: Surfaces speak for the character

## Task 6: chat on `Studio`

**Description:** `surfaces/mcp.py` builds a `Studio` (`Studio.load`), never the page. Its text
reads `name`, `description`, `plain`, `note_example` and `home` from the character (no `home`:
the share line is left out). The roadmap line goes. `make_skin(asset?, image_path?, note?)`:
any Cardano NFT ID (another policy: default rules, local only) or a picture file (today's
checks: image suffix, exists, ≤20 MB), exactly one of them. `regen_skin` likewise.

**Acceptance criteria:**
- [x] Chat tests: another policy's NFT and a picture file each make one try (fake model); neither lands in the gallery; giving both or neither is refused in plain words
- [x] With the robot character, `init` and the tool descriptions speak of robo and its `plain` words; nothing says green or frog
- [x] `mcp.py` doesn't import `page.py` (test); all earlier chat tests pass

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_mcp_server.py`; `make lint test`

**Dependencies:** T5, T1
**Files:** `src/fraug/surfaces/mcp.py`, `tests/test_mcp_server.py`
**Scope:** M
**Notes:** the same picture file opens the same item (new `Library.find_upload`, used by chat only; page uploads still make a new item each time), so `regen_skin(image_path)` redoes the SKIN `make_skin` made. `make init CAP=` in chat text became `fraug init --cap`. `skill/SKILL.md` still says "plain green fraug": true for fraug, and the `skill` module owns it.

## Task 7: the page's words and colour from the character

**Description:** `/api/state` gains `character` (name, description, note example, plain, accent,
reasons with labels, quick notes). `index.html` builds the review chips, the quick-note chips,
the note placeholder and the "plain" wording from it, and sets `--accent` (renamed from
`--frog`) from `accent` (neutral default). `test_no_character_in_code` covers
`surfaces/static/*.html`.

**Acceptance criteria:**
- [x] No "frog", "clay" or fraug's green hex in `surfaces/static/`
- [x] For fraug, `/api/state.character` gives the same chip labels, order and quick-note text the page showed (compared with the T1 baseline strings)
- [x] For the robot, `/api/state.character` speaks of robo

**Verification:**
- [x] `.venv/bin/pytest -q tests/test_page.py tests/test_server.py tests/test_no_character_in_code.py`; `make lint test`; real page check in Checkpoint 3

**Dependencies:** T5, T1
**Files:** `src/fraug/surfaces/{desk,static/index.html,static/traits.html}`, `tests/test_page.py`, `tests/test_no_character_in_code.py`
**Scope:** M
**Notes:** `--accent-dark` is `color-mix(in srgb, var(--accent) 70%, black)`: for fraug about `#2c642a` where the page had `#2c6b28` (a shade off; say so to the owner). The two light green tints follow the accent too; the base greys stay (no redesign). The redo placeholder reads `e.g. more frog` (the pack's `note_example`; it said `e.g. more frog, no rat teeth`), and the meme note's says `make them look exhausted…`. New `GET /api/character` (free, tiny) so the trait guide gets the colour without fetching every item. Labels are HTML-escaped (forks write them).

## Task 8: boundaries and docs

**Description:** `test_boundaries.py`: page and chat import only `surfaces.studio`/`desk`;
no surface reads `library/` paths or calls the engine's model itself; chat never imports page.
Batch's pilot reads `traits-all.json` through a `sources` helper instead of opening the cache
itself. README: commands (`fraug …`), chat setup, what a fork changes for the page and chat.

**Acceptance criteria:**
- [x] Boundary tests pass; a deliberate violation in a scratch copy fails them (checked once, not committed)
- [x] README has no `python -m fraug.<module>` left; it says what to change for existing chat setups

**Verification:**
- [x] `make lint test`; test-name diff against `d7dfeb8` shows no test lost

**Dependencies:** T6, T7
**Files:** `tests/test_boundaries.py`, `src/fraug/surfaces/batch.py`, `src/fraug/sources/registry.py`, `README.md`
**Scope:** S
**Notes:** the pilot reads traits through `Entry.all_traits(root)` (a plain-words error if the file is missing). Violation check done once by appending forbidden imports and a cache path to `page.py` and `mcp.py`: 5 boundary tests failed; files restored. README gained "Your own character" (what each `character/` key changes on the page and in chat).

## Checkpoint 3
- [x] Every success criterion in `spec/SPEC-surfaces.md` checked
- [x] Real run: page looks and reads as before (fraug's green, same chips and words), prompt views equal the baseline, `fraug mcp` answers a real handshake and `init`, spend $0.00; no paid click
- [x] Owner review (approved 2026-12-15); then the next module specs: `teach`, `gallery`, `skill`

**Checkpoint 3 results (2026-12-15):** 327 passed, lint clean, goldens identical. Test names against `d7dfeb8`: none lost except `test_only_the_one_collection_for_now`, which pinned chat refusing other policies; decision 3 reverses that, and `test_any_cardano_nft_or_a_picture_gets_a_skin_that_stays_local` replaces it. Real page (`fraug run`): 7 free endpoints 200, `/api/state` equal to the baseline apart from the new `character` block, the 3 prompt views equal, review chips built by the page's own code from the live state byte-identical to the old hard-coded chips, quick-note text identical, accent `#3f8f3a`, spend $0.00; stopped. Real `fraug mcp`: initialize, tools/list, init and spend answered, nothing on stderr. No paid call.

