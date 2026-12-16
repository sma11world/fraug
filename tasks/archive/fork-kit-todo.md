# Tasks: fork-kit

Spec: `spec/SPEC-fork-kit.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint`, `make test` and `make check-gallery` green (check each exit code), goldens
byte-identical, then one commit. No paid call, ever. Never run `make init`, `make batch` or
`make bakeoff`. Never change a rule's wording or a real SKIN, and don't push. New projects are made
only in temporary folders.

## Before T1: baseline (free)

- [x] Save at the plan's commit: test names, `/api/state`, and the exported skill

## Phase 1: An engine without fraug

## Task 1: fraug's own tests move to `character/tests/`

**Description:** Tests about fraug itself move with `git mv` or are split out: the golden prompts,
its rules, words and chips, its first collection, its skill, and the words that may never be
published. `make test` runs both folders. `check-character` accepts `tests/`.

**Acceptance criteria:**
- [x] Every baseline test name still runs, in one of the two folders
- [x] The golden prompts file is byte-identical, and the guard that the real `character/` is untouched covers both folders
- [x] With `character/tests/` absent, `make test` still works

**Verification:** `make test`; compare the names with the baseline
**Dependencies:** None
**Files:** `character/tests/*`, `tests/*` (moves), `tests/conftest.py`, `pyproject.toml`, `src/fraug/character.py`
**Scope:** M
**Notes:** no test was lost and four were added. The guards (no internet, real `character/` untouched) are in `tests/guards.py`, loaded for both folders. `make lint` covers `character/` too.

## Task 2: the engine's tests use made-up characters

**Description:** In `tests/`, the default character is the robot and the fake chain uses its policy.
The remaining tests stop loading the real `character/`.

**Acceptance criteria:**
- [x] No file in `tests/` names fraug's policy, rules or wording, or reads the real `character/` (a test says so; the untouched guard is the one exception)
- [x] On a throwaway copy with the robot as its `character/`, the whole suite passes (today: 46 fail, 11 can't start)
- [x] Every baseline test name is still there

**Verification:** `make test` here and in the copy
**Dependencies:** T1
**Files:** `tests/conftest.py`, `tests/fake_chain.py`, about 10 test files (mechanical), `tests/fixtures/characters/robot/*`
**Scope:** L, one mechanical change
**Notes:** no test was lost. Two tests in `character/tests/` keep it so: no file in `tests/` holds fraug's policy, rules or words, and the robot's prompts, page words and chat say nothing of fraug. The skill's name checks use a published robot made for the test.

## Task 3: a character without a collection: pack, sources and engine

**Description:** `default_collection` and `collections/` become optional. `character.collection`
gives empty rules when there are none. New fixture: `mascot`. The registry lists nothing, and the
first added collection becomes the default.

**Acceptance criteria:**
- [x] The mascot is valid, and its prompts build for an upload, another NFT and a meme
- [x] `default_collection` is still required, and checked, when there are collections
- [x] `add-collection` on the mascot writes the collection and makes it the default; fraug's `character.toml` keeps its comments when a second one is added

**Verification:** `pytest tests/test_character.py tests/test_sources.py tests/test_prompt.py`
**Dependencies:** T2
**Files:** `src/fraug/character.py`, `src/fraug/sources/{__init__,registry}.py`, `tests/fixtures/characters/mascot/*`, `tests/test_character.py`, `tests/test_sources.py`
**Scope:** M
**Notes:** `default_collection` is written by adding one line, so a character's comments stay. A fingerprint can't be looked up without a collection (it's a hash), and the message says so.

## Task 4: a character without a collection: page, chat, commands and skill

**Description:** The spec's table, row by row.

**Acceptance criteria:**
- [x] The mascot makes a SKIN from a picture, one from a unit hex, and a meme, on the page and in chat (fake model)
- [x] **Random** is hidden; a fingerprint, `batch`, `fingerprints` and `teach` each say what to do instead, without a traceback
- [x] `check-gallery` is OK; the mascot's skill leaves out sharing and teaching and passes every skill test

**Verification:** `pytest tests/test_studio.py tests/test_mcp_server.py tests/test_server.py tests/test_skill.py tests/test_cli.py`
**Dependencies:** T3
**Files:** `src/fraug/surfaces/{studio,mcp,batch}.py`, `src/fraug/surfaces/static/index.html`, `src/fraug/teach/__main__.py`, `src/fraug/skill/`, tests
**Scope:** M
**Notes:** fraug's chat text and exported skill are byte-identical to before. A part in the skill's templates can now hold another.

## Checkpoint 1

- [x] The suite passes here, on a copy with the robot and on a copy with the mascot as `character/`
- [x] fraug's page state and exported skill equal the baseline
- [x] Review with owner (held to the end: run until finished)

## Phase 2: The two commands

## Task 5: words: the article, the plural and the page's heading

**Description:** Optional `article` and `plural` in `character.toml`, with defaults, used by chat, the
page and the skill. The page's title and heading use the character's name.

**Acceptance criteria:**
- [x] An owl reads "an owl" and a fox reads "foxes" everywhere; fraug's chat text and skill are unchanged
- [x] The page says "<name> meme machine"

**Verification:** `pytest tests/test_character.py tests/test_mcp_server.py tests/test_skill.py tests/test_page.py`
**Dependencies:** T4
**Files:** `src/fraug/character.py`, `src/fraug/surfaces/{mcp,studio}.py`, `static/index.html`, `src/fraug/skill/`
**Scope:** M
**Notes:** fraug's chat text and skill are byte-identical; its page heading reads the same.

## Task 6: the starter files and `make_project`

**Description:** `src/fraug/kit/` with `ENGINE_PATHS`, the starter (character files, README, one test)
and `make_project(dest, answers)`. The project is a git repo with one commit and a `fraug` remote.

**Acceptance criteria:**
- [x] Its `character/` is valid with awkward answers: quotes, accents, a line break, a JPEG
- [x] A fake `.env`, `data/` and `library/` in the source never get in; every tracked file is an engine path or on the stays-behind list
- [x] A folder with something in it is refused, and a failure halfway leaves nothing; with no git identity the files are staged and it says so
- [x] Nothing outside the engine names fraug's character, policy or repo; it's under 5 MB plus its pictures

**Verification:** `pytest tests/test_kit.py`
**Dependencies:** T4, T5
**Files:** `src/fraug/kit/{__init__,starter/*}`, `pyproject.toml`, `tests/test_kit.py`
**Scope:** M
**Notes:** pictures are saved upright, as PNG and without phone data (a photo can say where it was taken). `fraug add-collection`'s own `write` adds a collection, so there's one way.

## Task 7: `fraug new-character`

**Description:** The five questions or their options, the checks, the summary and the yes. A policy ID
goes through `add-collection`'s checks. It ends with the next three steps.

**Acceptance criteria:**
- [x] Works by answering and with options only; a wrong answer is explained and asked again
- [x] Nothing is written before the yes, and the default is no
- [x] A failed policy lookup stops before anything is written and says the policy can be added later

**Verification:** `pytest tests/test_kit.py tests/test_cli.py`
**Dependencies:** T6
**Files:** `src/fraug/kit/__main__.py`, `src/fraug/__main__.py`, `Makefile`, `tests/test_kit.py`
**Scope:** M
**Notes:** with no terminal and no --yes it writes nothing and says so. Tried in a real terminal, too.

## Task 8: `fraug update`

**Description:** Replace the engine's paths with a version's, staged and not committed, then check the
character in a new process.

**Acceptance criteria:**
- [x] Between two versions with changed, added and removed engine files and a changed fraug, the engine matches the new version and `character/`, `config.json` and `README.md` are byte-identical
- [x] It refuses uncommitted engine changes, an unknown version, and a version that isn't fraug, changing nothing
- [x] It says when the character isn't valid under the new version, and how to undo

**Verification:** `pytest tests/test_kit.py`
**Dependencies:** T6
**Files:** `src/fraug/kit/{__init__,__main__}.py`, `src/fraug/__main__.py`, `tests/test_kit.py`
**Scope:** M
**Notes:** the list of engine files is read from the new version too, so a later fraug can add a folder; it can never name one that is the project's own.

## Checkpoint 2

- [x] Two projects made by the command, with and without a collection, pass their own lint, tests and gallery check
- [x] An update between two real versions works in one of them
- [x] Review with owner (held to the end: run until finished)

## Phase 3: The way in

## Task 9: `check-character` says if it's ready

**Description:** It also builds every prompt and the skill, and prints notes that never fail: no redo
reasons, a small reference picture, rules still the starter's, no `home`.

**Acceptance criteria:**
- [x] A prompt or skill that can't be built is a problem with a plain message; notes keep the exit code 0
- [x] fraug has no problems and no notes; a fresh project has the expected ones

**Verification:** `pytest tests/test_character.py tests/test_kit.py tests/test_cli.py`
**Dependencies:** T6
**Files:** `src/fraug/kit/ready.py`, `src/fraug/__main__.py`, tests
**Scope:** S
**Notes:** the command moved to `kit/ready.py`, since it builds the skill and `character.py` must not. fraug has no problems and no notes.

## Task 10: `docs/`, the guide and a shorter README

**Description:** What isn't about fraug moves from the README to `docs/`. New:
`docs/your-own-character.md`, in the spec's seven steps. The skill's name checks also cover `docs/`.

**Acceptance criteria:**
- [x] Every command, path and link in `docs/` and both READMEs exists (tested)
- [x] The guide says what costs money and how much before each paid step
- [x] No README section is lost: each is in `docs/` or still there, listed in this task's notes

**Verification:** `pytest tests/test_docs.py`; read it from start to end
**Dependencies:** T7, T8, T9
**Files:** `docs/*.md`, `README.md`, `src/fraug/kit/starter/README.md`, `tests/test_docs.py`
**Scope:** M
**Notes:** where each README section went: Run it → `docs/running.md` (the first three commands stay); Use it from a chat app → `docs/chat.md`; Contribute SKINs and Add a collection → `docs/collections.md`; Teach a collection → `docs/teaching.md`; Your own character → `docs/your-own-character.md`; The chat skill → `docs/skill.md`. The notes for people who used fraug before are together in the README. `tests/test_docs.py` also checks options (`--cap`) and headings in links.

## Task 11: CI, boundaries, the last sweep and a try in the browser

**Description:** `make test-kit` makes both kinds of project and runs their own checks; CI runs it.
Boundary test: nothing imports `kit`. Then, by hand, follow the guide for a new mascot, with a fake
model in a real browser and in chat.

**Acceptance criteria:**
- [x] `make test-kit` passes, and fails if an engine test needs fraug
- [x] The hand try works on the page and in chat, with no word about fraug's character
- [x] No leftovers: old test paths, unused helpers, README links

**Verification:** `make test-kit`; screenshots; `grep`
**Dependencies:** T10
**Files:** `.github/workflows/ci.yml`, `Makefile`, `tests/kit/*`, `tests/test_boundaries.py`
**Scope:** M
**Notes:** `make test-kit` failed as it should when an engine test needed fraug's character. Tried by hand in a project with its own `make setup`: pictures from an NFT and a file, a meme, REVIEW and /teach on the page; a picture and a meme in a real Claude chat; nothing about fraug's character in either. Fake model, $0.00. Removed the unused `registry.for_unit`.

## Checkpoint 3

- [x] Every success criterion in `spec/SPEC-fork-kit.md` checked; $0.00 spent; `gallery OK`
- [x] No test lost without a reason (compared with the baseline names)
- [x] Owner review; then the V2 launch plan
**Notes:** fraug compared with the baselines: 3,142 SKINs, prompts, exported skill and chat words the same; the page's state only gained `collections` and `one`. All baseline test names are still there except `test_readme_names_commands_not_modules`, renamed `test_the_guides_name_commands_not_modules` (the README's half is in `character/tests/test_fraug.py`). $0.00 spent.

