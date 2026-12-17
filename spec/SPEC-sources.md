# Spec: sources — V2

Status: implemented on branch `v2` (Tasks 1–8), approved 2026-12-15. Module 2 of 8 in `capability-map.md` (no module dependencies; reads
`character/` through `fraug.character`, which shipped in `pack-format`).

## Objective

One clear answer to "what is fraug absorbing this time?" Today that answer is spread over
`nft.py` (chain lookups, plus a hard-coded `POLICY_ID`), `registry.py` (the list of collections in
`collections/*.json`, the active one, the add wizard, and gallery paths with a `legacy_paths`
exception) and checks in `generate`, `server`, `mcp_server`, `batch` and `gallery`.

After this module:

- **A collection is one folder.** `character/collections/<slug>/` holds the collection's chain
  facts and its taught rules together. `collections/*.json` and `POLICY_ID` are gone.
- **Every subject is one value.** A `Subject` says where the figure came from (the character's
  collection, another Cardano NFT, or an upload), with its image, traits and IDs. The engine
  (next module) takes a `Subject` and never asks the chain anything itself.
- **The right rules for the right collection.** A subject from collection X is drawn with X's
  rules. Another NFT or an upload uses the default collection's rules, as in V1.
- **Read-only, free.** Chain reads only (Koios, IPFS gateways). Nothing here spends or signs.

Who it serves: a contributor teaching fraug a new collection (`make add-collection` writes the
folder that `teach` then fills), and every module that needs a figure.

## What changes on disk

```
collections/e97a1fdf.json                      removed: its facts move into ↓
character/collections/e97a1fdf/collection.toml   gains a [source] table
data/nft/                                      local cache, replaced by ↓ (re-downloads itself)
data/sources/<slug>/                           local cache: index.json, <fp>.png, <fp>.json
```

`picks/` and `gallery/` don't move in this module (that's `gallery`). Their path helpers leave
`registry.Entry` and go to `gallery.py` unchanged, including the first collection's special
paths. The `gallery` spec removes that special case when it moves the files.

### `collection.toml` gains `[source]`

```toml
policy = "e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b"
figure = "a 3D toy figure from an NFT collection"
# … dropped words, traits, variants as before …

[source]
chain = "cardano"        # the only V2 value
assets = 3332            # counted on-chain when the collection was added
added = "2026-12-09"
```

`[source]` is required. `fraug.character` validates it (`chain` known, `assets` ≥ 1, `added` a
date), loads it as `CollectionRules.source` and round-trips it in `save_collection`. The
character's `schema` stays 1: V2 hasn't shipped, so there's no older V2 file to stay compatible
with.

### The active collection

The default is `character.toml`'s `default_collection`. Your own choice still lives in
`data/settings.json` (`"collection": "<slug>"`, set by `make use-collection`) and wins over the
default. An unknown slug in settings is an error that says what to run, as in V1.

## Python interface

A package that replaces `nft.py` and `registry.py`:

```
src/fraug/sources/
  __init__.py      Subject, the lookups, active_collection
  cardano.py       fingerprints (CIP-14), asset ID parsing, Koios + IPFS reads, the index
  registry.py      list, use, and the add-collection wizard
```

```python
@dataclass(frozen=True)
class Subject:
    kind: Literal["collection", "nft", "upload"]
    image: bytes                    # as fetched or uploaded; the library converts it to PNG
    traits: tuple[str, ...]         # metadata order; {"Hat": "Beanie"} becomes "Hat: Beanie"
    fingerprint: str | None         # asset1…; None for uploads
    unit: str | None                # policy + name hex; None for uploads
    collection: str | None          # slug when kind == "collection"

def nft(text: str, source: cardano.Collection, *, character: Character) -> Subject:
    """An asset1… fingerprint, unit hex or (in `source`'s collection) name hex. A unit from a
    policy that isn't one of the character's collections gives kind="nft"."""

def random_nft(source: cardano.Collection, *, character: Character, rng=None) -> Subject:
    """A random asset of `source`'s collection."""

def upload(data: bytes) -> Subject:
    """A picture the user gives: no traits, no IDs, never in a gallery."""

def rules_for(subject: Subject | dict, character: Character) -> CollectionRules:
    """The subject's own collection's rules; the default collection's for anything else.
    Also takes a library item's meta (it has `unit`), for runs made before."""

def active_collection(character: Character, settings_root: Path) -> CollectionRules: ...
```

Lookups take the `cardano.Collection` to read from (normally the active one), whose network
access goes through two injected functions (`get_json`, `get_bytes`), as now, so tests never
reach the network. (Changed from `settings_root` during T6, 2026-12-14: injecting the collection
is what lets tests use a fake chain.) Rate-limit retries, the gateway list, the duplicate-free paged index and
the "image hosted off IPFS" path keep their V1 behavior.

**Callers move to it:** `generate.skin_source` and the prompt's `collection` come from
`rules_for`; `server`'s `/api/nfts` and `/api/skins`, `batch`, `mcp_server` and `gallery
fingerprints` use the lookups and `active_collection`; `mcp_server`'s fallback to `POLICY_ID`
becomes the active collection's policy.

## Adding a collection

`make add-collection` keeps its steps, checks and messages (policy ID only; 56 hex; an asset unit
is turned into its policy only after a yes; a fingerprint can't be; already added; slug clash;
assets on-chain, at most 100,000; a summary; nothing written until yes, default no). What it
writes changes:

1. `character/collections/<slug>/collection.toml`, through `save_collection` (so it's validated):
   the policy, the `[source]` facts, and the default collection's `figure`, `dropped_words` and
   `dropped_traits` (as V1, where every registered collection's figure was "a 3D toy figure";
   edit it if a collection's art is different). It gets no trait rules and no variants: those
   are taught for each collection.
2. `data/sources/<slug>/index.json` (local cache).
3. `picks/<slug>/fingerprints.txt` and `picks/<slug>/approved.json`, as today, until `gallery`
   moves them.

Then "Next:" names the paths to commit. Re-running on a half-finished add redoes it, as now.

## Tech Stack

Unchanged: Python 3.11, `httpx` (Koios, IPFS), `tomli-w` through `save_collection`. No new
dependencies.

## Commands

```
make add-collection [POLICY=<hex> YES=1 ACTIVATE=1]   # unchanged interface
make collections                                      # list; * marks the active one
make use-collection SLUG=<slug>
make check-character                                  # now also checks each [source]
make test / make lint
```

## Project Structure (changes)

```
src/fraug/sources/__init__.py   new: Subject, nft, random_nft, upload, rules_for, active_collection
src/fraug/sources/cardano.py    from nft.py, without POLICY_ID
src/fraug/sources/registry.py   from registry.py, without collections/*.json, Entry paths, legacy_paths
src/fraug/nft.py                removed
src/fraug/registry.py           removed
src/fraug/gallery.py            takes the gallery/picks/skins path helpers (unchanged behavior)
src/fraug/character.py          [source] in CollectionRules, validation, save
collections/                    removed
tests/test_sources.py           new (from test_nft.py, test_registry.py)
tests/test_nft.py, test_registry.py   removed (their cases move, none dropped)
```

## Code Style

As before (`../SPEC.md`, `SPEC-pack-format.md`). Each wizard step stays a plain function, input in,
result or one-sentence error out, so every bad input is tested without a terminal.

## Testing Strategy

1. **Every V1 case survives.** Each test in `test_nft.py` and `test_registry.py` moves to
   `test_sources.py`, rewritten for the new paths only. The count is compared before and after.
2. **Subjects.** A collection asset, another policy's unit, a fingerprint, a name hex, a random
   pick, an upload: each gives the right `kind`, IDs and traits. Mapping-style metadata gives
   `"Key: Value"` traits.
3. **Rules follow the subject.** With a second collection in a test character, its subject gets
   its own trait rules and the default's don't leak in; another NFT and an upload get the default
   collection's rules.
4. **The wizard.** It writes a valid `collection.toml` (checked by `check_character`) with the
   default's dropped words and no trait rules; the scripted and interactive runs; every refusal.
5. **Golden prompts.** Unchanged and byte-identical (the first collection's subjects use its own
   rules, which are the same rules as before).
6. **Offline.** All network goes through fakes, as now.

## Boundaries

- **Always:** keep the chain access read-only; keep NFTs named by fingerprint or hex only; keep
  every V1 wizard check and message; run `make lint test` before each commit.
- **Ask first:** changing what the wizard asks, its defaults or its limits (100,000 assets);
  adding a chain or a metadata format; any change to the golden prompts.
- **Never:** sign or send anything on-chain; put a readable NFT or collection name in a file,
  commit or message; make a network call in a test.

## Success Criteria

- [x] `src/fraug/nft.py`, `src/fraug/registry.py`, `collections/` and `POLICY_ID` are gone; no
      `legacy_paths` outside `gallery.py`.
- [x] `character/collections/e97a1fdf/collection.toml` has `[source]` (3,332 assets, added
      2026-12-09), and `make check-character` says OK.
- [x] `make collections` lists the first collection as active; `make use-collection` switches.
- [x] A test character with two collections: each subject is drawn with its own collection's rules.
- [x] `make add-collection POLICY=<hex> YES=1` (faked network) writes a collection folder that
      validates, with the default's dropped words and no trait rules.
- [x] All 50 golden prompts are byte-identical; every moved V1 test still runs.
- [x] `make lint test` passes; no network in tests; no new dependencies.

## Out of Scope (Deferred)

- Moving `picks/` and `gallery/` under the collection folder, and dropping the first
  collection's special paths: `gallery`.
- Chat tools for NFTs from other policies and for uploads (a V1 known limit): `surfaces` (this
  module makes them possible: `nft()` and `upload()` take any of them).
- Other chains, metadata formats other than CIP-25 and CIP-68, and reading trait categories from
  metadata (V3).

## Decisions

1. **New collections start with no trait rules** (owner, 2026-12-14), unless they're specified
   for that collection. They inherit only the default collection's `figure`, `dropped_words` and
   `dropped_traits`. Trait rules are taught per collection.
2. **CIP-68 NFTs are read too** (owner, 2026-12-17). Their metadata comes from the datum Koios
   returns with the asset; the index leaves out the helper tokens CIP-67 labels (reference 100,
   royalty 500 and others), keeping only 222 and 444.
