# Tasks: teach

Spec: `spec/SPEC-teach.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint` and `make test` green (check each exit code, not a piped tail), goldens
byte-identical, then one commit. No paid call, ever. Never run `make init`, `make batch` or
`make bakeoff`. Never save a rule into the real `character/`.

## Before T1: baseline (free)

- [x] Save at `466d515`: test names, `fraug prescreen list` output, the 3 prompt views, `/api/state`
      and `/api/review` from the real page. Stop the page.

## Phase 1: Feedback and live rules

## Task 1: the `teach` package, with the right collection

**Description:** `git mv` `rules_report.py` → `teach/evidence.py` and `prescreen.py` →
`teach/prescreen.py`. Prescreen cards use `rules_for(meta, character)` instead of the default
collection. `fraug rules --help` prints help. `playbook/report.md` is gitignored.

**Acceptance criteria:**
- [x] A second collection's SKIN gets its own rules in its prescreen card (test)
- [x] `fraug prescreen list` equals the baseline; `fraug rules --help` writes nothing (test)
- [x] No `fraug.prescreen` or `fraug.rules_report` left in `src/`, `tests/`, `Makefile`, README or `skill/`

**Verification:** `pytest tests/test_prescreen.py tests/test_rules_report.py tests/test_cli.py tests/test_skill_export.py`; `make lint`; `make test`
**Dependencies:** None
**Files:** `src/fraug/teach/{__init__,evidence,prescreen}.py`, `src/fraug/__main__.py`, `src/fraug/surfaces/desk.py`, `skill/SKILL.md` (commands only), `.gitignore`, tests
**Scope:** M
**Notes:** `fraug rules` runs `fraug.teach` (its `__main__`), so importing the package never loads a module twice. Test files changed only their import paths.

## Task 2: every redo is recorded

**Description:** `Library.record_reject` takes the run and an optional `note`. `Studio.make`
records the run being replaced (the refined run, else the newest) once the new run succeeds,
unless that run already has an entry. Prescreen's scoring follows the spec's approval rule.

**Acceptance criteria:**
- [x] A typed redo, a refine, a restart and a chat `regen_skin` each record one entry with the note; a first run and memes record none
- [x] A failed or refused run records nothing; a grid redo with chips records one entry, not two
- [x] Redo, then approve the earlier try: prescreen still scores that run as passed; chip entries score as before

**Verification:** `pytest tests/test_library.py tests/test_studio.py tests/test_prescreen.py tests/test_server.py`; `make lint`; `make test`
**Dependencies:** T1
**Files:** `src/fraug/engine/library.py`, `src/fraug/surfaces/studio.py`, `src/fraug/teach/prescreen.py`, tests
**Scope:** M
**Notes:** instead of skipping a run that already has an entry (which would drop a second note on the same try), the grid passes `record=False` when it has recorded chips. An empty note leaves the old entry shape.

## Task 3: the rules file in the tool's layout

**Description:** Rewrite `character/collections/e97a1fdf/collection.toml` through
`save_collection`. Nothing else in the commit.

**Acceptance criteria:**
- [x] Parsed data is equal before and after; goldens byte-identical
- [x] Saving it again changes no byte

**Verification:** compare `tomllib` data with `git show HEAD:…`; `make check-character`; `make test`
**Dependencies:** None
**Files:** `character/collections/e97a1fdf/collection.toml`
**Scope:** XS

## Task 4: changed rules are used at once

**Description:** `Studio` re-reads the character before a run or prompt view when its files
changed. The desk's background redos go through `Studio.make`.

**Acceptance criteria:**
- [x] Edit a rule in a temporary pack: the next prompt view, run, background redo and chat run all use it
- [x] An invalid pack refuses the run with the checker's message; the fake model isn't called and nothing is charged; fixing the file recovers
- [x] An unchanged pack is not loaded again; a character given directly (as tests do) still works

**Verification:** `pytest tests/test_studio.py tests/test_mcp_server.py tests/test_server.py`; `make lint`; `make test`
**Dependencies:** T2
**Files:** `src/fraug/surfaces/{studio,desk}.py`, `src/fraug/character.py`, tests
**Scope:** M

## Checkpoint 1
- [x] Lint, tests, goldens; no test name lost
- [x] Prescreen output and the 3 prompt views equal the baseline; `git status character/` clean

## Phase 2: Evidence, guide, rules

## Task 5: trait records

**Description:** `TraitRecord` and `records(library, character, slug)` as the spec counts them:
per NFT, first try under the rule in force, compared with the collection. Reads archived runs.
`fraug rules` writes the active collection's report from the same records.

**Acceptance criteria:**
- [x] Changing a rule restarts that trait's record and no other's
- [x] A trait seen only beside a failing one isn't a candidate when it passes elsewhere; the 5 / 20% / 1.5× limits are tested on both sides
- [x] Two collections, other NFTs and uploads never mix; Claude's verdicts and waiting SKINs never count
- [x] 3,000 generated items take under 2 seconds (measured once, noted here)

**Verification:** `pytest tests/test_teach.py tests/test_rules_report.py`; `make lint`; `make test`
**Dependencies:** T1, T2
**Files:** `src/fraug/teach/evidence.py`, `tests/test_teach.py`, `tests/test_rules_report.py`
**Scope:** M
**Notes:** runs save `rules.json` because searching the old prompt can't see a rule that was only shortened; spec updated. 3,000 items took 0.42 s. The fixed start date (2026-11-30) is gone.

## Task 6: the guide moves into the pack

**Description:** Convert `playbook/trait-guide.json` to
`character/collections/e97a1fdf/trait-guide.json` (fingerprint references, no `status`, no
general text). `teach/guide.py` reads and writes it. `check-character` validates it. `/traits`
keeps working on it until T9.

**Acceptance criteria:**
- [x] The same 40 traits, `good`/`bad` texts and 33 references, in order (test reads the old file through git, and skips if that history is gone)
- [x] The checker names the file and key for a bad reference or an unknown key; a collection without a guide is fine
- [x] A reference not in the library resolves to `gallery/<fingerprint>.webp`

**Verification:** `pytest tests/test_teach.py tests/test_character.py tests/test_server.py`; `make check-character`; `make lint`; `make test`
**Dependencies:** T1
**Files:** `src/fraug/teach/guide.py`, `src/fraug/character.py`, `src/fraug/surfaces/desk.py`, `character/collections/e97a1fdf/trait-guide.json`, tests
**Scope:** M
**Notes:** the old-against-new comparison was run once against `466d515` (equal) and not kept as a test: it would fail as soon as the owner stars another picture. New guard in `conftest.py`: the suite fails if a test changes the real `character/`.

## Task 7: save and propose rules

**Description:** `teach/rules.py` and the `Teach` class: `preview`, `save_rule`, `propose`,
`proposals`, `records`. Commands `fraug teach list | show | propose`. Saving a rule clears its
proposal.

**Acceptance criteria:**
- [x] Save, replace and remove change only that trait's line; a stale `expected` raises `RuleChanged` and writes nothing; a dropped trait is refused in plain words
- [x] `preview` equals the prompt sent after saving, and writes nothing
- [x] `propose` writes only under `data/teach/<slug>/`; no command saves a rule (test lists the subcommands)

**Verification:** `pytest tests/test_teach.py tests/test_cli.py`; `fraug teach list` on the real repo; `git status character/` clean; `make lint`; `make test`
**Dependencies:** T3, T4, T5, T6
**Files:** `src/fraug/teach/{__init__,rules,__main__}.py`, `src/fraug/__main__.py`, tests
**Scope:** M
**Notes:** rules are saved as one line (line breaks become spaces). Traits that are only in the guide are listed too, so the 13 without a rule stay visible.

## Checkpoint 2
- [x] Lint, tests, goldens; no test name lost except those the spec replaces
- [x] `fraug teach list`, `show` and `fraug rules` run on the real repo; `character/` unchanged
- [x] Review with owner (accepted 2026-12-15)

## Phase 3: The page

## Task 8: review leaves the desk

**Description:** `teach/review.py` takes the queue, bulk review, set aside, restart and the
background redos, unchanged. Approving comes in as a callable. `App` joins desk and review.

**Acceptance criteria:**
- [x] `test_server` passes unedited
- [x] `desk.py` holds only approve, unlock, picks, gallery list, thumbnails, state and balance (and the old guide routes until T9)
- [x] `/api/review` from the real page equals the baseline

**Verification:** `pytest tests/test_server.py tests/test_boundaries.py`; `make lint`; `make test`
**Dependencies:** T1, T4
**Files:** `src/fraug/teach/review.py`, `src/fraug/surfaces/{desk,page}.py`, `tests/test_boundaries.py`
**Scope:** M
**Notes:** `App` got its own module, `surfaces/app.py`, so page.py stays routes only; the boundary test pins page.py to `app` and `studio`.

## Task 9: the `/teach` page

**Description:** `teach.html` replaces `traits.html`, as the spec lists it. Routes:
`GET /teach`, `GET /api/teach`, `POST /api/teach/{preview,rule,ref}`. `RuleChanged` is a 409.
The main page links to it.

**Acceptance criteria:**
- [x] See a failing trait, preview, save, and see its record restart, all through the routes (test)
- [x] Every POST needs `X-Fraug`; rule, note and proposal text is escaped; `/traits` answers 404
- [x] With the robot, no fraug words or colour; references show with an empty library

**Verification:** `pytest tests/test_server.py tests/test_page.py tests/test_no_character_in_code.py`; `make lint`; `make test`
**Dependencies:** T7, T8
**Files:** `src/fraug/surfaces/static/{teach,index}.html`, `src/fraug/surfaces/{page,desk}.py`, tests
**Scope:** M
**Notes:** page tests are in the new `tests/test_teach_page.py` (robot character); the one `/traits` test in `test_server` went with the page. `GET /gallery/<fingerprint>.webp` is new, so references show without the owner's library.

## Task 10: "Try it"

**Description:** `POST /api/teach/try` redoes up to 5 waiting or set-aside SKINs of this
collection with the trait, oldest first, one try each, in the background. The button shows the
count and cost, and is off when there are none.

**Acceptance criteria:**
- [x] The cost on the button equals what the ledger records (fake model)
- [x] Never an approved SKIN, another collection's, or one already being redone; a second click can't double up
- [x] At the cap it stops, says so and spends no more; a set-aside SKIN returns to review only once its new try exists

**Verification:** `pytest tests/test_teach.py tests/test_server.py tests/test_boundaries.py`; `make lint`; `make test`
**Dependencies:** T9
**Files:** `src/fraug/teach/{__init__,review}.py`, `src/fraug/surfaces/{page.py,static/teach.html}`, tests
**Scope:** M
**Notes:** SKINs already made under the current rule are left out, so a second click moves on to the next ones instead of paying for the same ones again. Replaced tries nobody judged are marked `retried` in `item.json` and don't count as failures.

## Task 11: the whole loop, boundaries and docs

**Description:** One test for reject → candidate → propose → save → next run. Boundary and
no-character tests cover `teach/`. README: "Teach a collection", the commands, and the new paid
button.

**Acceptance criteria:**
- [x] The loop test passes on a second collection with the robot, through the page and chat, with no restart
- [x] `teach/` imports no HTTP, desk or page code, and `studio` doesn't import `teach` (tests)
- [x] README's steps match the real commands and buttons

**Verification:** `make lint`; `make test`; test-name diff against `466d515`
**Dependencies:** T10
**Files:** `tests/{test_teach,test_boundaries,test_no_character_in_code}.py`, `README.md`
**Scope:** S

## Checkpoint 3
- [x] Every success criterion in `spec/SPEC-teach.md` checked
- [x] Real run on the repo: page, `/teach`, review and commands work; prompt views equal the baseline; $0.00; `character/` unchanged; page stopped
- [x] The same page on a temporary copy with made-up reviews and a fake model: the loop works end to end
- [x] Owner review (accepted 2026-12-15); then the `gallery` spec
