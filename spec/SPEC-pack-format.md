# Spec: pack-format — V2

Status: implemented and accepted. Module 1 of 8 in `capability-map.md` (no dependencies).

## Objective

Make the character **data**, not code. The repo's one character, fraug, lives in `character/`:
its identity, reference images, PFP prompt, house rules, redo chips and the rules taught for each
NFT collection. The engine reads that folder and knows nothing about frogs.

Who it serves:

- **A contributor** grows fraug by teaching it another collection: a new
  `character/collections/<slug>/`, written by the `teach` tools or by hand in a PR, with no Python.
- **A forker** with their own branded character (a snake, say) replaces `character/` with
  theirs and trains their own collections, with no Python.
- **The other modules** (`engine`, `teach`, `gallery`, `skill`) read one typed, validated
  `Character` object instead of importing constants from `playbook.py` and `prompt.py`.

Done means: fraug's data is in `character/`, its prompts are byte-identical to V1, a non-frog test character works through the same code,
and a broken folder is refused with a message naming the file and key.

## What `character/` holds

```
character/
  character.toml               identity, schema version, naming rule, references   (hand-written)
  prompts.toml                 templates: pfp (required); meme, meme_chosen, refine (optional)
  rules.toml                   house rules for every PFP; redo reason chips          (hand-written)
  refs/                        reference images (≥1), in the order character.toml lists them
  refs/mine/                   a user's own references, gitignored (V1's refs/mine/)
  collections/<slug>/
    collection.toml            policy, figure wording, dropped traits, trait rules, variants
                                                                      (written by teach and by people)
  skill/                       the chat skill's own words, all optional: about.md, reviewing.md,
                               history.md, examples/<key>-bad.webp and <key>-good.webp
```

Reserved paths, specified by their own modules and only checked for existence here:
`collections/<slug>/trait-guide.json` (`teach`; since 2026-12-15 validated by the checker:
`{"traits": {name: {category, good, bad, refs, by}}}`, all optional, `refs` as fingerprints), `collections/<slug>/picks/` and
`collections/<slug>/gallery/` (`gallery`; in use since 2026-12-15). `skill/` is in use since 2026-12-15 and checked: no unknown
file, and every example has its pair (`skill`).

**Reading and writing.** Every file is read with the standard library's `tomllib`.
`collection.toml` is also written by the tools, using **`tomli-w`** (new dependency, approved), through
one function, `save_collection`, that validates first and then writes atomically. A rewritten
file keeps its data but not its comments or line folding, so notes about a rule go in the rule's
own text, not in TOML comments. `character.toml`, `prompts.toml` and `rules.toml` are only ever
written by people, so they keep the `"""…\` line folding that makes long prompts readable.

### `character.toml`

```toml
schema = 1
name = "fraug"                                 # what prompts call the character
description = "a small handmade clay frog character"
references = ["refs/fraug-original.png"]
naming = "fingerprint-only"                    # how NFTs may be referred to; the only V2 value
default_collection = "e97a1fdf"
note_example = "more frog"                    # optional: example redo note shown by chat tools

[skill]                                        # optional: the chat skill (`skill`)
name = "fraug-skin"                            # default: "<name>-skin"
home = "https://github.com/…/fraug-skin"       # where it's published, if it is
```

### `prompts.toml`

`str.format` templates with a closed set of placeholders. The validator refuses any other.

| Template | Required | Placeholders | V1 source |
|---|---|---|---|
| `pfp` | yes | `{base}` `{last}` `{figure}` | `prompt._MUTATION` |
| `meme` | no | `{refs}` `{name}` `{description}` | `prompt._BASE` |
| `meme_chosen` | no | `{refs}` `{name}` `{description}` | `prompt._CHOSEN` |
| `refine` | no | `{note}` `{name}` `{description}` | `prompt.build_refine_prompt` |

A missing optional template falls back to the engine's character-neutral default, filled from
`name` and `description`. That is how meme mode works for every character. fraug sets all four,
with its V1 wording.

### `rules.toml`

```toml
general = """Strict house style. Never draw: …"""   # appended to every PFP prompt

[reasons]                                          # redo chips, in display order
ears = "Absolutely no ears of any kind anywhere: …"
other = ""                                         # empty: the user's typed note
```

### `collections/<slug>/collection.toml`

```toml
policy = "e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b"
figure = "a 3D toy figure from an NFT collection"   # what the last image is, for this collection

dropped_words = ["tag", "teeth", "tooth", "nose", "whisker", "ear"]   # whole words, plurals too
dropped_traits = ["Earring"]                                          # exact trait names

[traits]                    # a rule for one trait, sent when the NFT has it
"Snorkel" = "The orange snorkel mask sits on fraug's forehead …"

[[variants]]                # per-NFT variety, picked by a stable hash of the fingerprint
when_trait = "Rat"
options = ["This fraug has no ears at all.", "…", "…"]
```

V1's generated `SKIN_COLOR_HEADS` become plain `[traits]` entries. V1's `TROUBLE` (every trait with
a rule) is derived as `collection.traits.keys()`.

## Python interface

New module `fraug.character`. It only returns values and has no side effects, except
`save_collection`.

```python
@dataclass(frozen=True)
class CollectionRules:
    slug: str
    policy: str
    figure: str
    dropped_words: tuple[str, ...]
    dropped_traits: tuple[str, ...]
    traits: Mapping[str, str]
    variants: tuple[Variant, ...]

    def kept_traits(self, traits: Sequence[str]) -> list[str]: ...
    def trait_rules(self, traits: Sequence[str]) -> list[str]: ...
    def variant_rules(self, traits: Sequence[str], seed: str) -> list[str]: ...

@dataclass(frozen=True)
class Character:
    root: Path
    name: str
    description: str
    references: tuple[Path, ...]
    templates: Templates            # all four, defaults already filled in
    general: str
    reasons: Mapping[str, str]
    collections: Mapping[str, CollectionRules]
    default_collection: str

def load_character(root: Path) -> Character:
    """Read and validate character/. Raises CharacterError listing every problem found."""

def check_character(root: Path) -> list[str]:
    """Every problem as 'file: key: what is wrong'; empty means valid."""

def save_collection(root: Path, rules: CollectionRules) -> Path:
    """Validate, then write collections/<slug>/collection.toml atomically."""
```

`prompt.py` keeps its builders, which now take a `Character` (and a `CollectionRules` for PFPs).
`playbook.py` is removed and its three functions become `CollectionRules` methods. Its users (`batch`, `server`, `prescreen`, `skill_export`,
`rules_report`) read from the loaded character instead.

## Validation

`check_character` reports every problem, not only the first. Each message names the file and the
key. It refuses:

- `schema` missing or not a version it knows
- a reference path that is missing, outside `character/`, or not a PNG/JPEG/WebP
- a missing `pfp` template, or an unknown placeholder in any template
- `naming` other than `fingerprint-only`
- a collection whose folder isn't the first 8 hex characters of its `policy`, a policy that isn't
  56 hex characters, or two collections with one policy
- `default_collection` not among the collections
- a trait rule for a trait that is also dropped (it would never be sent)
- a variant with fewer than two options
- unknown keys in any file (catches typos)

## Tech Stack

Python 3.11. Standard-library `tomllib` for reading. **New dependency: `tomli-w`** for writing
`collection.toml`.

## Commands

```
Check:  .venv/bin/python -m fraug.character check character   # also: make check-character
Test:   make test
Lint:   make lint
```

## Project Structure (changes)

```
character/                           new: fraug's data (from playbook.py, prompt.py, refs/)
src/fraug/character.py               new: Character, CollectionRules, load/check/save, CLI
src/fraug/prompt.py                  builders take a Character; no character text left in it
src/fraug/playbook.py                removed
refs/                                removed (moved to character/refs/)
tests/test_character.py              new
tests/golden/prompts.json            new: V1 prompts, recorded before the move
tests/fixtures/characters/           new: a minimal non-frog character ("robot") and broken ones
```

`collections/e97a1fdf.json`, `picks/` and `gallery/` don't move in this module. Moving them under
`character/collections/<slug>/` is the job of `sources` and `gallery`.

## Code Style

As V1 (see `../SPEC.md`): frozen dataclasses, keyword-only arguments, errors that name the file
and key. Mappings in the dataclasses are read-only (`MappingProxyType`).

## Testing Strategy

1. **Golden prompts first.** Before any data moves, a test records V1's output to
   `tests/golden/prompts.json` for a fixed set of inputs: every trait with a rule, a dropped trait,
   no traits, `Rat` with three seeds (one per variant), all three sources, one and three references,
   a note and no note, meme, meme chosen and refine. After the move, every prompt is byte-identical.
2. **A second character.** `tests/fixtures/characters/robot/`, a minimal non-frog character with no
   optional templates, builds PFP, meme and refine prompts with its own name and none of the words
   `frog`, `fraug` or `clay`.
3. **Validation.** One broken fixture per refusal rule; each message names the file and key; a
   folder with several faults reports all of them.
4. **Round trip.** `save_collection` then `load_character` gives back equal rules; an invalid
   collection is never written.
5. **No character in code.** A test fails if `src/fraug/**/*.py` contains `frog` or `clay`
   (case-insensitive). `fraug`, the harness name, is allowed.

All tests stay offline.

## Boundaries

- **Always:** record the goldens before moving any text; keep every move byte-identical; run
  `make lint test` before each commit.
- **Ask first:** any change to prompt or rule wording (a house-style change, not a refactor);
  changing the placeholder sets; any dependency beyond `tomli-w`.
- **Never:** change the prompts while refactoring; put character text back into `src/`; let
  `character/` run code (data only).

## Success Criteria

- [x] `make check-character` prints `character OK` and exits 0.
- [x] Every prompt in `tests/golden/prompts.json` comes out byte-identical.
- [x] `src/fraug/playbook.py` and `refs/` are gone; no `frog` or `clay` in `src/`.
- [x] The `robot` fixture builds PFP, meme and refine prompts with no frog wording, with no code
      change.
- [x] Each validation rule has a failing fixture whose message names the file and key.
- [x] `save_collection` round-trips, and refuses to write an invalid collection.
- [x] The tests for `batch`, `server`, `prescreen`, `skill_export` and `rules_report` pass
      (only import paths change).
- [x] `make lint test` passes.

## Added by `surfaces` (2026-12-15)

The surfaces read every word and colour about the character from the pack:

```toml
# character.toml (all optional)
plain = "original green fraug"   # what memes use until a look is chosen; default "original <name>"
accent = "#3f8f3a"               # the page's colour; default: the page's neutral colour
home = "https://…"               # where SKINs are shared; chat leaves that line out without it
[[quick_notes]]                  # one-click redo notes on the review page
label = "More frog"
text = "…"

# rules.toml: each reason is a table (the chip's label and the fix it adds to a redo)
[reasons.ears]
label = "Ears"
fix = "Absolutely no ears …"     # "" = the note the user types
```

## Out of Scope (Deferred)

- The review page writing rules (`teach` uses `save_collection`; this module only provides it).
- Moving `collections/`, `picks/`, `gallery/` under `character/collections/`: `sources`, `gallery`.
- **Trait-category rules (V3).** One rule per trait category (Body → costume, Head → skin
  color and texture, Ears → ignore), matched by metadata key or by name. Deferred because the
  first collection has no categories on-chain (a flat list of names), so it needs name
  matching, a prompt wording change and a paid check. V2's dropped words and per-trait rules
  cover the same ground. The data model leaves room: categories would be new keys in
  `collection.toml` under a bumped `schema`.
- Scaffolding a fork's `character/`: `fork-kit`.
- Naming rules other than `fingerprint-only`.

## Open Questions

None. Earlier rounds settled: the review tools write `collection.toml` (`tomli-w`); one
character per repo; trait categories go to V3; the general rules stay together (moving the
"Traits ending in Head…" sentence would change the prompts).
