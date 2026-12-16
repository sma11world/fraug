# Spec: gallery — V2

Status: implemented and accepted 2026-12-15 (decisions below). Module 6 of 8 in
`capability-map.md` (depends on `pack-format` and `sources`; also used by `surfaces` and `teach`,
all implemented on branch `v2`).

## Objective

The gallery is what a collection publishes: one approved SKIN per NFT, named by fingerprint,
shared through git. Today it holds 3,142 SKINs of the first collection, and every file has a
picks entry and a known fingerprint.

Three things are wrong with how it's kept. I reproduced each on a throwaway copy:

1. **Approving can silently replace someone's shared SKIN.** If the gallery already has a SKIN of
   that NFT, made on another machine or in an older library, **Approve** overwrites it without a
   word.
2. **Unlocking breaks the gallery.** The picks entry disappears while the picture stays, so
   `check-gallery` fails until something is approved again.
3. **CI's "never delete a SKIN" rule has a hole.** It reads `git diff`, which reports a renamed
   file as a rename. A PR that renames one SKIN's file over to another fingerprint passes as
   "nothing deleted". It also stops with an error when two branches share no history, which is
   what the V2 cutover does.

Two leftovers also belong here. The first collection still has special top-level folders, and
publishing still lives in `desk.py`.

**Who it's for:** the owner approving SKINs, contributors sending them by PR, and forks, which
start with an empty gallery for their own character.

**Done looks like:** a collection is one folder with everything it publishes; approving never
replaces a shared SKIN unless you say so; and CI proves that no SKIN was lost, even across the
cutover.

## Assumptions

1. Every one of the 3,142 files keeps its exact bytes. They move; they aren't re-encoded.
2. The picks format stays `{"<fingerprint>": {"item", "run", "try"}}`.
3. SKINs of other NFTs and uploaded pictures stay local in `collection/mine/`, as today.
4. The repo can carry the images in git: 148 MB now, about 45 KB per SKIN.

## Where things live

Everything a collection publishes goes in its own folder, at the paths `pack-format` reserved:

```
character/collections/<slug>/
  collection.toml          rules (teach)
  trait-guide.json         the guide (teach)
  gallery/<fp>.webp        approved SKINs, 1024 x 1024
  picks/approved.json      which try was approved
  picks/fingerprints.txt   the collection's fingerprints (hashes only)
collection/skins/<slug>/   your full-size PNGs (local, not committed)
```

- The first collection loses its special case: `top_level` goes and every collection has the
  same paths. `gallery/` and `picks/` at the top of the repo are gone, with no copies left behind.
- The move is one commit of renames. A test-run script compares each fingerprint's git blob
  before and after, and all 3,142 must match.
- Old links to `gallery/<fp>.webp` on GitHub stop working when V2 replaces `main`.
- A contributor commits one folder. A fork replaces `character/` and has no old images left over.

## Publishing

`fraug.gallery` owns these files. `desk.py` asks it and keeps no path or picks code of its own.

| You do | What happens |
|---|---|
| Approve, no shared SKIN yet | The PNG is saved locally, then the WebP and its picks entry are written |
| Approve, the shared SKIN came from this item | It is updated |
| Approve, the shared SKIN came from elsewhere | Nothing changes. The page shows both and asks; **Replace it** goes ahead |
| Bulk approve | Those SKINs are skipped and stay in review, and the page says how many |
| Unlock | The shared SKIN and its entry stay until you approve another try |

"From this item" means the picks entry names the same library item. Your older library's SKINs
count as "from elsewhere" in a new library, so you're asked before replacing them.

Publishing changes one entry at a time, and other people's entries are never touched. The picture
is written before its entry, and each write is atomic. If it stops in between, `check-gallery`
says so, and `fraug gallery` finishes the job.

`fraug gallery` publishes every SKIN approved in `library/` that the gallery doesn't have. It
never replaces one. Today it copies PNGs from `collection/skins/` and can leave a picture without
its entry.

## What CI checks

`fraug check-gallery` stays the one command, run on every PR and on `main`. It is free and
offline.

**The files** (as today, plus the last three):

- a valid fingerprint, listed in that collection's `fingerprints.txt`;
- a 1024 x 1024 WebP under 600 KB, with a picks entry holding only `item`, `run` and `try`;
- no gallery folder without a collection;
- every picks entry has its picture;
- no EXIF or XMP data, which can carry a place or a name;
- one still image, not an animation.

All 3,142 current files already pass the new checks. The whole check takes about 1.4 seconds.

A collection folder without a `collection.toml`, as an interrupted `add-collection` leaves, is
ignored when the character loads and reported here.

**Nothing is lost** (`fraug check-gallery --against origin/main`, on PRs). This moves from shell
in `ci.yml` to tested Python. It lists the SKINs in both versions by collection and fingerprint,
wherever their folder is:

- a SKIN in the old version that's missing from the new one is an error;
- a SKIN whose picture differs is a warning on that file: "replaces an existing SKIN; say why";
- a SKIN that only moved is fine.

It compares the two sets of files, not their history, so it also proves the V2 cutover keeps every
SKIN. Pictures found in V1's top-level `gallery/` count as the first collection's; that rule is
used only to read old commits.

A real takedown, for example a creator's request, still fails CI on purpose. The owner can merge
it anyway.

## Seeing the gallery

**Approved** in REVIEW lists only what your own library approved. In a fresh clone it says
"Nothing approved yet" beside 3,142 SKINs. It will show the collection's whole shared gallery,
newest local approvals first, with the same search, loading pictures as you scroll.

When you load an NFT that already has a shared SKIN, the page shows it with "Already in the
gallery" before you pay. Making another still works (Decision 4).

## Python interface

```python
# fraug.gallery
class AlreadyShared(Exception): ...     # the page shows 409 and asks

@dataclass(frozen=True)
class Pick:
    item: str
    run: int
    try_: int                           # "try" in the file

class Gallery:                          # one collection's published SKINs
    def __init__(self, folder: Path): ...            # character/collections/<slug>
    @classmethod
    def at(cls, slug: str, root: Path) -> Gallery: ...
    def skins(self) -> list[str]: ...                # fingerprints
    def picture(self, fingerprint: str) -> Path | None: ...
    def pick(self, fingerprint: str) -> Pick | None: ...
    def ask_first(self, fingerprint: str, item: str) -> None: ...  # raises AlreadyShared
    def publish(self, fingerprint: str, png: Path, pick: Pick, *, replace: bool = False) -> Path: ...
    def check(self, label: str = "") -> list[str]: ...  # problems, in plain words

def lost_and_changed(root: Path, against: str) -> tuple[list[Skin], list[Skin]]: ...
```

`gallery` imports the pack and `sources`, never the engine, `teach` or a surface. `desk` approves
in the library and then publishes, after asking the gallery whether it may.

## Behavior that must not change

| What | Pinned by |
|---|---|
| All 3,142 pictures, byte for byte, and their picks entries | the blob comparison; `check-gallery` |
| The 33 starred references still show on `/teach` | `test_teach_page` |
| Prompts | goldens |
| Approved SKINs are locked; only Unlock opens them | `test_server`, `test_library` |
| Other NFTs and uploads never reach the gallery | `test_server` |
| Batch skips NFTs the gallery already has | `test_batch` |
| Files and picks name NFTs by fingerprint only | `check-gallery`, `test_publish_guard` |

Changed on purpose: the paths; approving over a shared SKIN asks first; unlock keeps the picks
entry; `fraug gallery` reads the library.

## Tech Stack

Python 3.11 standard library, Pillow (already used), git (only for `--against`), pytest, ruff.
Nothing new.

## Commands

```sh
fraug gallery                              # publish approved SKINs the gallery doesn't have
fraug check-gallery                        # the files
fraug check-gallery --against origin/main  # and that no SKIN was lost
fraug fingerprints                         # the active collection's fingerprints.txt
make lint test check-gallery
```

## Project Structure

```
src/fraug/gallery/__init__.py    Gallery, Pick, AlreadyShared
src/fraug/gallery/image.py       PNG -> WebP
src/fraug/gallery/check.py       the file checks, and lost_and_changed
src/fraug/gallery/__main__.py    check-gallery and fingerprints
src/fraug/surfaces/publish.py    `fraug gallery`: it reads the library, which gallery/ may not
src/fraug/sources/registry.py    Entry loses top_level; the wizard writes to the new paths
src/fraug/surfaces/desk.py       approve, unlock, state, thumbnails, balance
.github/workflows/ci.yml         calls check-gallery --against instead of shell
README.md, LICENSE-ART.md, the chat guide and skill/SKILL.md: the new paths
```

## Code Style

As before: typed, small functions, plain-words errors. For example:

```python
def publish(self, fingerprint, png, pick, *, replace=False):
    shared = self.pick(fingerprint)
    if shared and shared.item != pick.item and not replace:
        raise AlreadyShared("The gallery already has a SKIN of this NFT, made elsewhere.")
    out = to_webp(png, self.folder / "gallery" / f"{fingerprint}.webp")
    self._write_pick(fingerprint, pick)  # last: an entry always has its picture
    return out
```

## Testing Strategy

- `test_gallery.py`, with temporary folders and the robot character: each row of the publishing
  table, a stop between picture and entry, two collections side by side, and each file check.
- `lost_and_changed` on small throwaway git repos: delete, rename onto another fingerprint, a
  move from the old layout, a replaced picture, a branch behind `main`, and no shared history.
- The three problems above each become a test that fails today.
- The page: the 409 and **Replace it**, bulk approve skipping, and the shared gallery with an
  empty library.
- No test writes to the real `character/`; the guard from `teach` now covers the images too.

## Boundaries

- **Always:** compare every blob before committing the move; write the picture before its entry;
  run `check-gallery` before a commit that touches the gallery.
- **Ask first:** replacing or removing any existing SKIN; changing image size or quality; a new
  dependency; pushing anything.
- **Never:** re-encode existing files; put an NFT's readable name in a file, path or commit;
  publish an upload or another collection's NFT; weaken the no-delete rule.

## Success Criteria

- [x] All 3,142 SKINs are in `character/collections/e97a1fdf/gallery/` with identical blobs, and
      `check-gallery` says OK.
- [x] No code, doc or workflow mentions the top-level `gallery/` or `picks/`, apart from reading
      old commits.
- [x] Approving over a SKIN made elsewhere changes nothing until you confirm, one by one or in bulk.
- [x] Unlock leaves `check-gallery` passing.
- [x] `--against main` passes for this branch, and fails for a deleted SKIN and for one renamed
      onto another fingerprint.
- [x] A fresh clone's **Approved** view shows the shared gallery.
- [x] `desk.py` holds no gallery path or picks code; the robot works with an empty gallery.
- [x] Goldens byte-identical; existing tests pass, apart from path changes and the behavior this
      spec replaces.
- [x] Real run: $0.00 spent and nothing in the gallery changed afterwards.

## Out of Scope (Deferred)

- **Images outside git (LFS, Releases, a bucket):** worth a look when a collection of 10,000
  (about 450 MB) is added. One folder per collection makes that move easier.
- **A public gallery website.**
- **Opening the PR from the page:** it needs a GitHub login.
- **Running CI's check from `main` instead of the PR's own code:** a PR that edits the checker
  still needs the owner to read it.
- **The V2 cutover:** it happens after `fork-kit`. This module only makes it provable.
- **The exported skill's wording beyond paths:** `skill`.

## Decisions (owner, 2026-12-15: all recommendations taken)

1. **The gallery lives in `character/collections/<slug>/gallery/`**, with everything else the
   collection owns. Links to today's `gallery/<fp>.webp` break when V2 replaces `main`.
2. **Approving over a shared SKIN made elsewhere asks first**, showing both. Bulk approve skips
   those and says how many.
3. **Unlock keeps the shared SKIN** and its entry until you approve another try.
4. **The page shows the shared gallery**, and "Already in the gallery" before you pay for an NFT
   that has a SKIN.
