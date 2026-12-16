# Tasks: gallery

Spec: `spec/SPEC-gallery.md` · Plan: `tasks/plan.md` · Branch: `v2`
Every task: `make lint`, `make test` and `make check-gallery` green (check each exit code), goldens
byte-identical, then one commit. No paid call, ever. Never run `make init`, `make batch` or
`make bakeoff`. Never re-encode, replace or delete a real SKIN, and don't push.

## Before T1: baseline (free)

- [x] Save at the plan's commit: test names, fingerprint → blob of all 3,142 SKINs, the picks file,
      the 3 prompt views, `/api/state`, `/api/review` and `/api/teach`. Stop the page.

## Phase 1: Proof, then the move

## Task 1: the `gallery` package and the new file checks

**Description:** `git mv` `gallery.py` into `gallery/` (`__init__`, `image`, `check`, `__main__`).
The check gains: every picks entry has its picture, no EXIF or XMP, one still image.

**Acceptance criteria:**
- [x] Each new check has a test that fails without it; an entry is reported even if the folder is empty
- [x] The real gallery is OK under the new checks, in under 3 seconds
- [x] `fraug gallery`, `check-gallery` and `fingerprints` work as before, and `--help` only prints help

**Verification:** `pytest tests/test_gallery.py tests/test_cli.py`; `make check-gallery`
**Dependencies:** None
**Files:** `src/fraug/gallery/{__init__,image,check,__main__}.py`, `src/fraug/__main__.py`, `tests/test_gallery.py`
**Scope:** M

## Task 2: nothing is lost

**Description:** `lost_and_changed(root, against)` and `check-gallery --against REF`. It reads the
old layout (top-level `gallery/` is the default collection, `gallery/<slug>/`) and the new one. CI
calls it on PRs instead of the shell. On GitHub, a warning or error is attached to its file.

**Acceptance criteria:**
- [x] On throwaway repos: a delete, a rename onto another fingerprint and a move to another collection are errors; a replaced picture is a warning; a move from the old layout is fine
- [x] Right on a merge commit, on a branch behind `main`, and with no shared history; an unknown ref is an error, never a pass
- [x] `--against main` is clean on this repo

**Verification:** `pytest tests/test_gallery.py`; `.venv/bin/fraug check-gallery --against main`
**Dependencies:** T1
**Files:** `src/fraug/gallery/{check,__main__}.py`, `.github/workflows/ci.yml`, `tests/test_gallery.py`
**Scope:** M

## Task 3: every collection in its own folder

**Description:** `git mv` `gallery/*` and `picks/*` to `character/collections/e97a1fdf/{gallery,picks}/`.
`paths()` has one rule for all; `top_level` becomes `default` (it still picks the first
collection, but no longer decides a path). The wizard writes `picks/` in the new folder. Test
copies of `character/` leave the images out, and the guard reads pictures by size and time.

**Acceptance criteria:**
- [x] Every fingerprint's blob and the picks file equal the baseline, checked while staged and after the commit
- [x] No `gallery/` or `picks/` at the top of the repo; a new collection's files land in its folder (test)
- [x] `--against main` clean; the 33 references show on `/teach`; batch still skips all 3,142
- [x] The suite takes no more than 3 s longer than before, and fails if a test changes the real gallery

**Verification:** `pytest tests/test_sources.py tests/test_gallery.py tests/test_batch.py tests/test_server.py`; the blob comparison; `make check-gallery`
**Dependencies:** T2
**Files:** the 3,144 moved files; `src/fraug/gallery/__init__.py`, `src/fraug/sources/registry.py`, `src/fraug/surfaces/desk.py`, `tests/conftest.py`, path updates in tests
**Scope:** L (small code, many files; can't be split without a broken commit)
**Notes:** found while testing: a half-added collection now leaves its picks inside `character/`, which stopped the whole character from loading. The loader skips such a folder and `check-gallery` names it.

## Task 4: the words follow

**Description:** README, `LICENSE-ART.md`, the Makefile comments, the chat guide, the wizard's
"next steps" and `skill/` name the new paths. `SPEC-pack-format.md` says the paths are in use.

**Acceptance criteria:**
- [x] No doc, message or comment mentions the top-level folders, except where old commits are read
- [x] README's "Contribute SKINs" is one folder to commit, and says a takedown needs the owner
- [x] The exported skill builds and passes the publish guard

**Verification:** `grep` for the old paths; `pytest tests/test_skill_export.py tests/test_publish_guard.py tests/test_mcp_server.py`
**Dependencies:** T3
**Files:** `README.md`, `LICENSE-ART.md`, `Makefile`, `src/fraug/surfaces/mcp.py`, `src/fraug/sources/registry.py`, `skill/`
**Scope:** S

## Checkpoint 1
- [x] Lint, tests, goldens; test names compared with the baseline
- [x] Real page: state, review, prompts and `/teach` equal the baseline apart from picture URLs; $0.00; page stopped
- [x] Review with owner (accepted 2026-12-15)

## Phase 2: Publishing

## Task 5: one class publishes

**Description:** `Gallery(folder)` with `skins`, `picture`, `pick`, `publish` and `check`. It
raises `AlreadyShared` (a 409 on the page). `desk` approves, then publishes, and loses its path
and picks code. Unlock no longer touches the gallery.

**Acceptance criteria:**
- [x] The picture is written before its entry; a stop in between leaves something `check` reports
- [x] Publishing one SKIN leaves every other entry as it was, also from several threads (test)
- [x] Unlock leaves the picture, its entry and a passing check; approving another try updates both
- [x] Approving over a SKIN made elsewhere is a 409: nothing is locked, saved or changed

**Verification:** `pytest tests/test_gallery.py tests/test_server.py tests/test_boundaries.py`
**Dependencies:** T3
**Files:** `src/fraug/gallery/__init__.py`, `src/fraug/surfaces/{desk,page}.py`, tests
**Scope:** M
**Notes:** which collections are shared now comes from the loaded character, so `Desk` lost its separate list of entries. Free commands get their setup from `Engine.offline`.

## Task 6: ask before replacing

**Description:** The 409 carries the shared picture. The page shows it beside the try, with
**Replace it** and **Keep the shared one**. Bulk approve skips those SKINs, which stay in review,
and reports them.

**Acceptance criteria:**
- [x] **Replace it** is the only thing that sends `replace`; after it, the entry names the new item
- [x] Bulk approve answers with how many it skipped, and the page says so
- [x] Both approve buttons (grid and rows) ask; the dialog works by keyboard and can be dismissed

**Verification:** `pytest tests/test_server.py tests/test_page.py`; a real browser on a temporary copy
**Dependencies:** T5
**Files:** `src/fraug/surfaces/{app,desk,page}.py`, `src/fraug/teach/review.py`, `src/fraug/surfaces/static/index.html`, tests
**Scope:** M

## Task 7: `fraug gallery` reads the library

**Description:** It publishes every SKIN approved in `library/` whose picture or entry is missing,
for every collection, and never replaces one. It lists the ones made elsewhere that it left alone.

**Acceptance criteria:**
- [x] It repairs a publish that stopped halfway; a second run changes nothing
- [x] Uploads, other NFTs and SKINs made elsewhere are never published or replaced
- [x] On the real repo it changes nothing
- [x] `gallery/` still imports no engine code: the command that reads the library is `fraug.surfaces.publish`

**Verification:** `pytest tests/test_gallery.py`; `.venv/bin/fraug gallery`; `git status` clean
**Dependencies:** T5
**Files:** `src/fraug/surfaces/{publish,desk}.py`, `src/fraug/__main__.py`, `Makefile`, tests
**Scope:** S
**Notes:** built with Task 5: the old command used the code Task 5 removed.

## Checkpoint 2
- [x] Lint, tests, goldens; the spec's three problems each have a test that failed before the fix
- [x] Review with owner (accepted 2026-12-15)

## Phase 3: Seeing it

## Task 8: Approved shows the shared gallery

**Description:** `/api/gallery` lists the working collection's shared SKINs: approved here first,
newest first, then the rest. It takes `q`, `offset` and `limit`. The page loads 60 at a time as
you scroll. Your own approved NFTs and uploads still show, marked as local.

**Acceptance criteria:**
- [x] With an empty library, Approved shows the collection's gallery and its count (test and real page)
- [x] Search works over the fingerprints; one collection never shows another's
- [x] The first page answers in under 0.3 s with 3,142 SKINs; with the robot and no gallery it says there are none yet

**Verification:** `pytest tests/test_server.py`; a real browser, free
**Dependencies:** T5
**Files:** `src/fraug/surfaces/{app,desk}.py`, `src/fraug/surfaces/static/index.html`, tests
**Scope:** M
**Notes:** the first page answers in 0.01 s with 3,142 SKINs. Rows still lists only your own approvals, because that is where you unlock.

## Task 9: "Already in the gallery"

**Description:** Loading an NFT, by ID or at random, answers with its shared SKIN if it has one.
The page shows the picture and the words before the paid button, which still works.

**Acceptance criteria:**
- [x] Shown for a collection NFT with a shared SKIN; not for other NFTs, uploads or ones without
- [x] Nothing is added to the library beyond what loading adds today, and nothing is paid

**Verification:** `pytest tests/test_server.py tests/test_page.py`; a real browser on a temporary copy
**Dependencies:** T8
**Files:** `src/fraug/surfaces/app.py`, `src/fraug/surfaces/static/index.html`, tests
**Scope:** S
**Notes:** committed with Task 8. The shared SKIN is part of `/api/state`, so the notice shows whenever the NFT is open, not only right after loading it.

## Task 10: boundaries and the last sweep

**Description:** Boundary tests for `gallery/`, the README's Approved and replace steps, and a
search for leftovers.

**Acceptance criteria:**
- [x] `gallery/` imports no engine, teach or surface code; `desk.py` names no gallery or picks path (tests)
- [x] The robot publishes, checks and shows a gallery of its own from empty (test)
- [x] README matches the real commands and buttons

**Verification:** `make lint`; `make test`; `make check-gallery`; test names against the baseline
**Dependencies:** T4, T6, T7, T9
**Files:** `tests/{test_boundaries,test_gallery}.py`, `README.md`
**Scope:** S

## Checkpoint 3
- [x] Every success criterion in `spec/SPEC-gallery.md` checked
- [x] Real run: page and commands work, $0.00, all 3,142 blobs equal the baseline, page stopped
- [x] On a temporary copy with a fake model: approve, ask, replace, unlock and bulk skip in a real browser
- [x] Owner review (accepted 2026-12-15); then the `skill` spec
