# Spec: teach — V2

Status: implemented and accepted 2026-12-15 (decisions below). Module 5 of 8 in `capability-map.md` (depends on `engine` and
`pack-format`; also uses `sources` and `surfaces`, all implemented on branch `v2`).

## Objective

Teaching a collection means: make SKINs, review them, see which traits keep failing and why,
write a rule for the trait, and check that the rule worked. V1 did this once, for the first
collection, partly by hand. The pieces exist but the loop doesn't close:

- **Nothing writes a rule.** `make rules` prints candidates and says to edit
  `collection.toml`. `save_collection` exists, but only `add-collection` calls it.
- **It only knows the default collection.** Prescreen gives Claude the default collection's
  rules for every SKIN, and the report mixes all collections together. Both are wrong as soon as
  there is a second collection.
- **The report loses evidence.** Only chips ticked in the grid are recorded. A redo with a typed
  note, a refine or a restart records no reason, so the most specific feedback never shows up.
- **The report can't tell if a rule worked.** It counts everything since a fixed date
  (2026-11-30), so a trait fixed last week still looks broken. It also blames every trait on a
  rejected SKIN equally.
- **The trait guide and the rules are separate.** `playbook/trait-guide.json` covers 40 traits
  and `collection.toml` has 33 rules; 27 are in both. 13 guide entries have no trait rule (Rat
  is covered by its variants). The page edits only the guide's reference pictures, and the model
  never sees the guide.
- **The guide only works with the owner's library.** It names local items, so on a machine
  without them its reference pictures are missing. All 33 have a copy in `gallery/`.
- **A saved rule wouldn't be used.** The page and chat read `character/` once, at start.

After this module:

- **One page, `/teach`, runs the loop** for the active collection: the trait's record, its
  rejected and approved pictures, its rule in an editor, and the exact prompt it produces.
- **Saving writes `collection.toml`**, and the next picture uses it, on the page and in chat.
- **Each trait's record starts again when its rule changes**, so you can see if it worked.
- **Claude can read the evidence and propose a rule**, for free. A person saves it.

Who it serves: the owner; a contributor teaching fraug a new collection; a fork teaching its
own character. A new collection still starts with no trait rules.

## What changes on disk

```
src/fraug/teach/
  __init__.py     Teach: what the page and the command line call
  review.py       queue, bulk review, set aside, restart, background redos   ← desk.py
  evidence.py     each trait's record, from the library                      ← rules_report.py
  rules.py        change one trait's rule; proposals
  guide.py        the trait guide: good / not this / references              ← desk.py
  prescreen.py    Claude's first look                                        ← prescreen.py
src/fraug/rules_report.py, prescreen.py          removed
src/fraug/surfaces/static/traits.html            becomes teach.html
character/collections/<slug>/trait-guide.json    ← playbook/trait-guide.json
data/teach/<slug>/proposals.json                 Claude's proposed rules (local, not committed)
```

`desk.py` keeps approve, unlock, picks, the gallery list, thumbnails, page state and the
balance. `gallery` takes the publishing parts. Bulk review calls the desk to approve.
`playbook/skins.md` stays where it is: the exported skill reads it, so `skill` decides.

## The evidence

For one collection, counted per NFT on its **first** try under the rule in force:

| Outcome | When |
|---|---|
| passed | that run was approved |
| failed | it was rejected, redone, refined, restarted or set aside |
| waiting | no decision yet; not counted |

- **"Under the rule in force"** means the run was sent exactly the trait's current rule. Each
  run saves the trait rules it was sent (`rules.json`). Runs from before that are matched by
  looking for the rule in their `prompt.txt`; text alone can't tell when a rule is only
  shortened (changed while building, 2026-12-15).
- **Every redo is recorded.** `rejects` entries in `item.json` gain an optional `note`; redo,
  refine and restart add one with the typed note and no reasons. Old entries stay valid, and
  earlier notes are read from each run's `note.txt`.
  An entry with no reasons never overrides an approval of that same run, so going back to an
  earlier try still counts as passed, here and in the prescreen score.
- **A trait is compared with its collection.** It is a candidate when at least 5 NFTs are
  judged, 20% or more failed, and that is at least 1.5 times the collection's rate. Today the
  bar is 15 seen and 20%, with no comparison. Counts are always shown next to percentages.
- **A try replaced by "Try it" before anyone judged it** is marked `retried` in `item.json` and
  isn't counted, so trying a rule never makes the SKIN's other traits look worse.
- **Refines and edited prompts** say nothing about a rule, so they're never the try that counts.
- Claude's prescreen verdicts stay separate and never count as evidence.

`fraug rules` still writes `playbook/report.md`, now for the active collection and from this
evidence. The file becomes gitignored: the README calls it local, but git would commit it today.

## Writing a rule

`Teach.save_rule(trait, text, expected)`:

1. Reads `collection.toml` fresh. If the rule no longer equals `expected` (another tab, a
   `git pull`), it raises `RuleChanged` and writes nothing.
2. Sets the rule, or removes it when `text` is empty. Refuses a trait the collection drops.
3. Writes through `save_collection` (validated, atomic).

Only trait rules are written this way. House rules, dropped words, variants and prompts are
still edited by hand.

**The file's layout changes once.** `save_collection` keeps the data but not the line folding,
so the first save would turn the hand-folded 122 lines into 61 long ones. One commit does that
alone, with the golden prompts proving nothing changed. After it, a rule edit is a one-line diff.

**Rules take effect at once.** Before each run and prompt preview, `Studio` re-reads the
character if its files changed. If they are invalid, the run is refused with the checker's
message and nothing is paid. A batch keeps the rules it started with.

## Python interface

```python
# fraug.teach
class RuleChanged(Exception): ...      # the page shows 409

@dataclass(frozen=True)
class TraitRecord:
    trait: str
    rule: str                          # "" when it has none
    judged: int
    failed: int
    collection_rate: float
    reasons: tuple[tuple[str, int], ...]
    notes: tuple[str, ...]             # what people typed, newest first
    rejected: tuple[Path, ...]         # pictures, newest first
    approved: tuple[Path, ...]
    # and: waiting; rate and candidate are worked out from the counts

class Teach:
    def __init__(self, studio: Studio, *, slug: str): ...
    def records(self) -> list[TraitRecord]: ...            # candidates first
    def preview(self, trait: str, text: str) -> str: ...   # full prompt, nothing written
    def save_rule(self, trait: str, text: str, *, expected: str) -> TraitRecord: ...
    def propose(self, trait: str, text: str, why: str) -> None: ...
    def proposals(self) -> dict[str, Proposal]: ...
    def toggle_reference(self, trait: str, fingerprint: str | None) -> list[str]: ...
```

It knows no HTTP and raises `Studio`'s errors plus `RuleChanged`.

## The page: `/teach`

Replaces `/traits`, in the same plain style. For each trait, candidates first:

- its record ("7 of 18 failed, collection 8%"), top reasons and typed notes;
- rejected and approved pictures side by side, and the references you starred;
- the rule in a text box, Claude's proposal next to it if there is one, **Preview prompt** and
  **Save rule**;
- **Try it on N waiting SKINs · $X** (Decision 2): the oldest that don't have the rule in force
  yet, so a second click moves on instead of paying for the same ones again.

Reference pictures come from the library, or from `gallery/<fingerprint>.webp` when the item
isn't on this machine.

## Claude's part

```sh
fraug teach list                          # candidates and their records (JSON lines)
fraug teach show "Clown Head"             # record, rule, guide text and picture paths
fraug teach propose "Clown Head" --text "…" --why "…"
```

All free and offline. Claude looks at the pictures itself, as it does for prescreen. There is no
command that saves a rule, so a proposal waits on the page until a person saves it.

## The trait guide

- Moves to the path `pack-format` reserved, and `check-character` validates it.
- References become fingerprints instead of item ids (each item id ends with one).
- `status` goes (always "draft"), and so does the general text (`rules.toml` holds the rules).
- `good` and `bad` stay as notes for people. They are never sent to the model.

## Behavior that must not change

| What | Pinned by |
|---|---|
| Prompts, byte for byte, until someone saves a rule | goldens |
| Review, bulk review, aside and restart: requests, answers, errors | `test_server` |
| Prescreen commands and output for the first collection | `test_prescreen` |
| Cost and cap: every picture is one `Engine.run` | `test_boundaries` |
| Approved SKINs are locked; nothing here reruns one | `test_server`, `test_engine` |

Changed on purpose: `/traits` and `/api/traits*` go; prescreen uses each SKIN's own
collection's rules; `fraug rules` counts differently; `fraug rules --help` prints help (today it
ignores the flag and writes the report).

## Tech Stack

Python 3.11 standard library, `tomli-w` (already a dependency), pytest, ruff. Plain HTML and
JavaScript. Nothing new.

## Commands

```sh
fraug run          # the page; teach at http://127.0.0.1:8765/teach
fraug teach list | show TRAIT | propose TRAIT --text … --why …
fraug rules        # playbook/report.md for the active collection
fraug prescreen …  # unchanged
make lint test
```

## Code Style

As before: typed, small functions, plain-words errors. For example:

```python
def save_rule(self, trait: str, text: str, *, expected: str) -> TraitRecord:
    rules = self._read()  # from disk, not the copy loaded at start
    if rules.traits.get(trait, "") != expected:
        raise RuleChanged(f"The rule for {trait} changed since you opened it. Reload to see it.")
    traits = {k: v for k, v in rules.traits.items() if k != trait or text}
    if text:
        traits[trait] = text
    save_collection(self.character_dir, replace(rules, traits=traits))
    return self.record(trait)
```

## Testing Strategy

- `test_teach.py`, with a fake model, the robot character and two collections: evidence resets
  when a rule changes; typed notes count; a trait that only appears beside a bad one isn't a
  candidate; saving, removing, a stale save and a dropped trait.
- One test for the whole loop: reject, see the candidate, save, and the next run's prompt holds
  the new rule without a restart, through both the page and chat.
- Prescreen and evidence use the second collection's rules for its SKINs.
- Guide migration: the same 40 traits, texts and 33 references. References still show with an
  empty library.
- Boundaries: `teach` imports no HTTP and reaches the engine through its package; no character
  words in `teach/` or `teach.html`.
- Tests write only to temporary copies of `character/`, never the real one.

## Boundaries

- **Always:** validate before writing; show the cost before a paid click; one commit per task.
- **Ask first:** changing any rule text in `character/` (this module moves files and layout, not
  wording); any new paid action beyond Decision 2; any new dependency.
- **Never:** save a rule without a person's click; pay for a picture under rules that don't
  validate; rerun or unlock an approved SKIN; call a paid model in a test; commit `library/`,
  `data/` or a key.

## Success Criteria

- [x] On `/teach`, a person can go from a failing trait to a saved rule without opening a file.
- [x] The next run uses a saved rule with no restart, on the page and in chat.
- [x] A trait's record restarts when its rule changes.
- [x] Two collections never share evidence, rules or guides; prescreen uses the right rules.
- [x] Typed redo notes, refines and restarts appear in the evidence.
- [x] Claude can list, read and propose from the command line, and cannot save.
- [x] The guide lives in `character/`, passes the checker and shows its references on a machine
      without the owner's library.
- [x] With the robot character, `/teach` shows no fraug words or colour.
- [x] Goldens byte-identical; no rule wording changed; existing tests pass, apart from the
      `/traits` and report tests this spec replaces.
- [x] Real run: page and commands work, $0.00 spent, `character/` unchanged afterwards.

## Out of Scope (Deferred)

- **Trait-category rules:** V3 (capability map decision 7).
- **Editing house rules, variants or dropped words on the page:** they affect many SKINs at
  once, and a hand edit in a PR is the right amount of friction.
- **Calling a text model to write rules:** it would add a paid service. Claude proposes instead.
- **Rules for the 12 guide traits that have none:** that changes prompts. Teach them later,
  with evidence.
- **Publishing, picks and approvals:** `gallery`. **Skill text** (it still names V1's
  `playbook.py`): `skill`.
- **Teaching from chat tools:** proposals use the command line for now.

## Decisions (owner, 2026-12-15: all recommendations taken)

1. **Claude proposes, a person saves** on the page. No command saves a rule.
2. **The "Try it" button is in:** up to 5 waiting or set-aside SKINs with the trait, one try each,
   the cost on the button, inside the cap. It is the only new paid action.
3. **A trait is a candidate** at 5 judged NFTs, 20% failed and 1.5 times the collection's rate.
4. **`/teach` replaces `/traits`**, with no redirect.
