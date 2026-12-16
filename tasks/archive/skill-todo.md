# Tasks: skill

Spec: `spec/SPEC-skill.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint`, `make test` and `make check-gallery` green (check each exit code), goldens
byte-identical, then one commit. No paid call, ever. Never run `make init`, `make batch` or
`make bakeoff`. Never change a rule's wording or a real SKIN, and don't push.

## Before T1: baseline (free)

- [x] Save at the plan's commit: test names, an export of today's skill, and `character/` text files

## Phase 1: Chat, and the character's own words

## Task 1: chat uses the shared SKIN

**Description:** `gallery_for` and the shared-SKIN lookup move from `desk.py` to `studio.py`.
`make_skin` returns the shared SKIN free. `fraugify_meme` picks its look in the spec's order and
says which one it used. `init`'s guide, the tool descriptions and the module text say the same.

**Acceptance criteria:**
- [x] `make_skin` for a shared NFT pays for nothing, shows the picture and says `regen_skin` makes another; `regen_skin` still makes one
- [x] A meme uses your approved try, then the shared SKIN, then your newest try, then the plain character (a test each); the model gets a PNG
- [x] An NFT of a second collection uses that collection's gallery; other NFTs and picture files behave as today
- [x] The page's answers are unchanged

**Verification:** `pytest tests/test_mcp_server.py tests/test_studio.py tests/test_server.py tests/test_boundaries.py`
**Dependencies:** None
**Files:** `src/fraug/surfaces/{studio,desk,mcp}.py`, `tests/test_mcp_server.py`, `tests/test_studio.py`
**Scope:** M

## Task 2: `[skill]` and `character/skill/`

**Description:** `character.toml` gains an optional `[skill]` table (`name`, `home`). `git mv`
the example pairs, the history and fraug's part of the reviewer's guide and README into
`character/skill/`. `Character` exposes them, and `check-character` validates them. The old
exporter reads the new places.

**Acceptance criteria:**
- [x] The skill's name defaults to `<name>-skin` in lowercase with hyphens; a name that breaks the specification's limits is reported
- [x] `check-character` reports an example without its pair and an unknown file in `skill/`; a character with no `skill/` is valid
- [x] The example pictures are byte-identical after the move; `SPEC-pack-format.md` describes the folder

**Verification:** `pytest tests/test_character.py tests/test_skill_export.py`; `make check-character`; export and compare with the baseline
**Dependencies:** None
**Files:** `src/fraug/character.py`, `src/fraug/skill_export.py`, `character/character.toml`, `character/skill/*`, `tests/test_character.py`, `spec/SPEC-pack-format.md`
**Scope:** M

## Checkpoint 1

- [x] `make lint`, `make test`, goldens identical; each row of the spec's chat table has a test
- [x] The old export differs from the baseline only where text moved
- [x] Review with owner (accepted 2026-12-15)

## Phase 2: The new text

## Task 3: the `skill` package: build, rules, lingo and reviewing

**Description:** `src/fraug/skill/` with `build(character)`, strict `{placeholder}` filling, and
`rules.py`. `references/rules.md` has the general rules, then one section per collection.
`lingo.md` and `reviewing.md` are generic templates, with the chips from `rules.toml` and the
character's own checks added. Reference pictures keep their own file names.

**Acceptance criteria:**
- [x] Every rule of every collection is in `rules.md` word for word (tested with two collections)
- [x] An unknown or unfilled placeholder is an error; building twice gives the same bytes and writes nothing
- [x] The robot's lingo and guide describe the robot, with no history or examples section

**Verification:** `pytest tests/test_skill.py tests/test_no_character_in_code.py`
**Dependencies:** T2
**Files:** `src/fraug/skill/{__init__,rules}.py`, `src/fraug/skill/templates/{lingo,reviewing}.md`, `pyproject.toml`, `tests/test_skill.py`
**Scope:** M

## Task 4: `SKILL.md` and setup, with the tests that keep them true

**Description:** The new `SKILL.md` in the spec's order, and `references/setup.md` (find or clone
the tool, `init`, connect Claude Code and Claude Desktop, your own pictures, troubleshooting).
Tests extract every command, chat tool, repo path and link from the built files.

**Acceptance criteria:**
- [x] At most 120 lines; the description is at most 1,024 characters and names profile pictures, memes, NFTs and uploaded pictures
- [x] The asking rule, "never approve or spend on your own", the key rule and the naming rule are in `SKILL.md`, and prices aren't
- [x] Each test fails on a made-up command, tool, path and link; your own pictures go in `character/refs/mine/`

**Verification:** `pytest tests/test_skill.py`
**Dependencies:** T1, T3
**Files:** `src/fraug/skill/templates/{SKILL,setup}.md`, `src/fraug/skill/__init__.py`, `tests/test_skill.py`
**Scope:** M
**Notes:** committed with Task 5, because `SKILL.md` points to `contributing.md`. The new tests caught a spending-cap message the old skill quoted that the tool never says.

## Task 5: README and contributing; nothing of fraug in the robot's skill

**Description:** `README.md` for people (what it makes, where it works, install, connect) with the
character's `about.md`, and `contributing.md`: sharing SKINs, `/teach` and `fraug teach`,
proposing a rule, adding a collection. A character without a `home` gets no pull request text.

**Acceptance criteria:**
- [x] The robot's whole skill has no "frog", "clay", fraug policy ID or fraug picture; "fraug" appears only as the tool's name
- [x] The README says it can't make pictures in a browser or on a phone, and why
- [x] Every section of today's skill has a new place or a reason it's gone, listed in this task's notes

**Verification:** `pytest tests/test_skill.py tests/test_publish_guard.py`; read both built skills
**Dependencies:** T4
**Files:** `src/fraug/skill/templates/{README,contributing}.md`, `character/skill/about.md`, `tests/test_skill.py`
**Scope:** M
**Notes:** where today's sections went: naming, asking and key rules → SKILL.md "Always"; finding the tool, setup and troubleshooting → setup.md; making and chat → SKILL.md; prescreen and reviewing → reviewing.md; contributing, rules → contributing.md; fraug's checks and example notes → character/skill/reviewing.md. Gone: V1's playbook.py steps and the first collection's policy ID in the text (rules.md has every collection's).

## Checkpoint 2

- [x] `make lint`, `make test`; both skills built into temporary folders and read from start to end
- [x] Review the text with owner (accepted 2026-12-15)

## Phase 3: Switch over

## Task 6: export safely, `--check`, and the old exporter goes

**Description:** `write(files, dest)`, `stale(files, dest)` and the command. `fraug skill` points
to the new package. Delete `skill_export.py`, its test and the top-level `skill/`.

**Acceptance criteria:**
- [x] Writes into a missing, empty or same-name folder; refuses another skill's folder or any other folder, changing nothing (a test each, including a repo with a README)
- [x] Files the skill no longer has disappear; `.git`, `LICENSE` and `LICENSE-ART.md` stay byte-identical
- [x] `--check` exits 0 right after an export and 1 after a rule changes, names the files and writes nothing

**Verification:** `pytest tests/test_skill.py tests/test_cli.py tests/test_publish_guard.py`; `fraug skill` into a temporary folder
**Dependencies:** T5
**Files:** `src/fraug/skill/{__init__,__main__}.py`, `src/fraug/__main__.py`, `Makefile`, `tests/test_skill.py`, `tests/test_publish_guard.py`, deletions
**Scope:** M
**Notes:** `--project` and `--skill` are gone too: the addresses are in `character.toml`. `make skill CHECK=1` runs the check.

## Task 7: boundaries, the repo README and the last sweep

**Description:** A boundary test for `skill`. The repo README covers the skill, `--check`,
`character/skill/` for forks, and where rule proposals go now. Remove leftovers.

**Acceptance criteria:**
- [x] Nothing imports `fraug.skill` except the command table; it builds without a key or settings
- [x] No mention of `playbook/skins.md`, top-level `skill/`, `skill_export` or `refs/mine/` at the repo root is left outside `tasks/archive/` and the specs

**Verification:** `pytest tests/test_boundaries.py`; `grep` for each old name
**Dependencies:** T6
**Files:** `tests/test_boundaries.py`, `README.md`, `.gitignore`, others the sweep finds
**Scope:** S
**Notes:** `SPEC.md` (V1) still names the old files; it's replaced at cutover.

## Task 8: use it in Claude Code; export `fraug-skin`

**Description:** In a temporary copy with a fake model and no key, run Claude Code with the
exported skill and the chat tools: a picture, a meme, an NFT the gallery has, and a redo with a
note. This uses the owner's Claude plan but no fal credit. Fix what goes wrong in the templates.
Then export to `../fraug-skin` and commit there on its `v2` branch.

**Acceptance criteria:**
- [x] For each paid request Claude states the price and waits; with a yes it makes exactly what it described
- [x] The NFT the gallery has comes back free; Claude approves nothing and asks for no key
- [x] `fraug skill --check ../fraug-skin` passes; its `LICENSE` files are unchanged; nothing is pushed

**Verification:** the saved transcripts; the fake model's call count; `git -C ../fraug-skin show --stat`
**Dependencies:** T7
**Files:** templates if needed; the `fraug-skin` repo
**Scope:** M
**Notes:** five chats in Claude Code with a fake model and no key (a picture with a redo, a meme, a shared SKIN, a new NFT, changing the key). Exported and committed in `fraug-skin` on `v2`, not pushed.

## Checkpoint 3

- [x] Every success criterion in `spec/SPEC-skill.md` checked; $0.00 spent; `gallery OK`
- [x] No test lost without a reason (compared with the baseline names)
- [x] Owner review (accepted 2026-12-15); then the `fork-kit` spec
