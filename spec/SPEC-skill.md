# Spec: skill — V2

Status: implemented and accepted 2026-12-15 (decisions below). Module 7 of 8 in `capability-map.md` (depends
on `pack-format` and `surfaces`; also uses `sources` and `gallery`, all implemented on branch `v2`).

## Objective

The skill is what people install so that Claude can make them a profile picture or a meme of the
character in a chat. `fraug skill` writes it from this repo, and it's published as `fraug-skin`.

**Users:** someone who wants a picture (first), someone who reviews or shares SKINs (second), and
someone who forked fraug for another character and wants the same skill for it.

What is wrong today (checked 2026-12-15, with a fake model on a temporary copy):

- **Chat pays for SKINs that already exist.** For an NFT whose SKIN is in the shared gallery,
  `make_skin` made a new one, and `fraugify_meme` ignored the shared SKIN and drew the plain
  character. That is 4 paid pictures, 3 of them of the wrong thing. Chat only looks in your own
  `library/`, so in a new clone all 3,142 SKINs are invisible to it.
- **Memes are missing from the skill's description**, which is what Claude reads to decide
  whether to use it. They get one sentence in the text.
- **It leads with the maintainer's work.** Making a picture in chat comes after setup and the
  page. The full text for reviewing, backtesting and opening pull requests loads every time.
- **Some instructions are wrong.**
  - `refs/mine/` should be `character/refs/mine/`. Pictures put in the folder it names are
    ignored by the tool, and git would commit them.
  - To propose a rule it says to edit `src/fraug/playbook.py`, which V2 removed.
  - It runs `python -m fraug.batch`, which no longer exists.
  - It never mentions `/teach`, `fraug teach` or adding a collection.
- **A fork can't use it.** Exported for the robot test character, the text still says "fraug" 77
  times, "frog" 33 times and "clay" 12 times. It ships the frog's example pictures and history,
  and it saves the robot's picture as `fraug-original.png`.
- **It knows one collection.** `rules.md` has only the default collection's rules.
- **Exporting can overwrite the wrong folder.** It writes `README.md` and replaces
  `assets/examples/` wherever `DEST` points, without looking first.
- **Nobody notices when it's out of date.** The published `fraug-skin` is behind this repo: it
  has no reviewer's guide or example pictures.

After this module:

1. In a chat, "make me a fraug from this picture" or "fraug this meme" leads to a picture after
   one clear cost question.
2. Chat never pays for a SKIN the gallery already has, unless the person asks for another.
3. `fraug skill` makes a correct skill for any character, from `character/` and generic templates.
4. A test fails when the skill names a command, chat tool or path that doesn't exist.

## Chat uses the shared gallery

| Chat tool | Today | After |
|---|---|---|
| `make_skin(asset)`, shared SKIN exists | Pays for a new one | Returns the shared SKIN free, and says `regen_skin` makes another (paid) |
| `make_skin(asset)`, you approved one | Returns yours free | No change |
| `regen_skin(asset)`, shared SKIN exists | Makes a try | No change |
| `fraugify_meme(image, asset)`, shared SKIN exists | Plain character | Uses the shared SKIN |

The order for a meme's look: your approved try, then the shared SKIN, then your newest unapproved
try, then the plain character. The answer always says which one was used. The shared WebP is sent
to the image model as a PNG, like every other picture. The gallery used is the one the NFT's own
collection has.

## What the skill contains

```
SKILL.md                      make a picture: the part that loads every time
README.md                     for people on GitHub: what it is, install, connect
references/setup.md           first-time setup, connecting the chat tools, troubleshooting
references/rules.md           generated: rules for every SKIN, then each collection's own
references/reviewing.md       Claude's first look, and how to judge
references/contributing.md    sharing SKINs, teaching a trait, proposing a rule, adding a collection
references/lingo.md           the words on the page and in chat
references/history.md         how the rules were learned (only if the character has one)
assets/<reference pictures>   the character
assets/examples/              rejected and approved pairs (only if the character has them)
```

`SKILL.md` covers, in this order:

1. **What to make:** a profile picture (from an NFT or any picture) or a meme.
2. **Which way to make it:** the chat tools if they are connected. Otherwise offer to connect
   them, or use the page.
3. **Making it:** call `init` first, say the price, ask, make, show, offer a redo with a note.
4. **Keeping it:** approve on the page. Claude never approves.
5. **Rules that always hold:** key and spending, and the NFT naming rule.
6. **Which reference to open** for everything else.

Limits, from the [Agent Skills specification](https://agentskills.io/specification): `name` at
most 64 characters (lowercase letters, digits, single hyphens), `description` at most 1,024, body
under 500 lines. Ours is stricter for the body: at most 120 lines (today 170).

It works wherever Claude can reach your computer: Claude Code, or Claude Desktop with the chat
tools connected. Claude in a browser or on a phone can't make pictures with it, because the tool
and your key stay on your machine. The README says so.

### The asking rule

Unchanged, and now stated once, near the top: **before every paid call, say what will be made and
what it costs, and wait for a yes.** One yes covers exactly the calls that were described. The
price comes from `init`, never from the skill's text, so a price change can't make it wrong.

## Where the words come from

Two sources, and no others:

- **Generic templates**, in `src/fraug/skill/templates/`, the same for every character. They hold
  no character words, and the existing "no character in code" test covers them too.
- **The character's files**, in `character/`:

| File | Needed | Used for |
|---|---|---|
| `character.toml` `name`, `description`, `plain`, `note_example`, `home` | yes, as today | Every template |
| `character.toml` `[skill]` `name`, `home` | no | The skill's name (default `<name>-skin`) and its GitHub address |
| `rules.toml` and each `collection.toml` | yes, as today | `rules.md`, the chip keys in `reviewing.md` |
| `skill/about.md` | no | The character's own part of the README |
| `skill/reviewing.md` | no | What to check on this character, added to the generic guide |
| `skill/history.md` | no | `references/history.md` (today `playbook/skins.md`) |
| `skill/examples/<key>-bad.webp`, `<key>-good.webp` | no | `assets/examples/` |

Templates use `{name}`-style placeholders like `prompts.toml`; an unknown one is an error. A
character with none of the optional files still gets a complete, correct skill.
`fraug check-character` reports an example without its pair, an unknown file in `skill/`, and a
skill name that breaks the limits above.

The top-level `skill/` folder goes away. `playbook/` keeps only the local `report.md`.

## Exporting safely

`fraug skill [DEST]` (default `../<skill name>`, so `../fraug-skin` here):

- writes into a folder that is missing, empty, or already holds a skill of the **same name**
  (a folder with only `.git`, a README or a license counts as empty). Anything else is refused,
  with nothing written;
- owns `SKILL.md`, `README.md`, `references/` and `assets/`: files it no longer makes disappear.
  Everything else (`.git`, `LICENSE`, `LICENSE-ART.md`) is never touched;
- builds everything before writing, so an error leaves the old skill as it was;
- gives the same bytes every time for the same repo.

`fraug skill --check [DEST]` writes nothing. It lists what is out of date and exits 1 if anything
is. The export never commits or pushes.

## Keeping it true

Tests read the exported skill, for fraug and for the robot, and fail if:

- a `fraug …` or `make …` command it names doesn't exist;
- a chat tool it names isn't in `tool_list`, or a chat tool is never mentioned;
- a repo path it names doesn't exist, apart from a short list of local ones (`.env`, `library/`…);
- a link between its own files is broken, or a picture it names is missing;
- a limit above is passed, or a placeholder is left unfilled;
- the robot's skill contains a word about fraug's character, or fraug's policy ID.

## Tech Stack

Python 3.11, Pillow, the standard library. No new dependency.

## Commands

```
fraug skill [DEST]            # write the skill (make skill DEST=…)
fraug skill --check [DEST]    # say whether it's up to date
fraug check-character         # also checks character/skill/
make lint test
```

`--project` and `--skill` go away: those addresses come from `character.toml`.

## Project Structure

```
src/fraug/skill/__init__.py      build(character) -> {path: bytes}
src/fraug/skill/export.py        write(files, dest); stale(files, dest)
src/fraug/skill/__main__.py      the command
src/fraug/skill/rules.py         rules.md
src/fraug/skill/templates/*.md   the generic text
src/fraug/character.py           [skill] and character/skill/
src/fraug/surfaces/studio.py     the shared SKIN of an NFT; the order of looks
src/fraug/surfaces/mcp.py        make_skin and fraugify_meme use it; the guide's words
character/skill/                 fraug's own words, history and example pairs
tests/test_skill.py              replaces test_skill_export.py
```

`skill` imports the character, the engine's prompt builder (for the example prompt). Its
tests compare the text with the command and chat tool lists. Only `fraug skill` runs it.

## Code Style

```python
def build(character: Character) -> dict[str, bytes]:
    """Every file of the skill, by path. Reads only character/ and the templates."""

def write(files: dict[str, bytes], dest: Path) -> list[str]:
    """Replace the skill in dest. Raises NotASkill, changing nothing, if dest holds something else."""
```

## Testing Strategy

- **Unit:** build for fraug, for the robot, and for a character with two collections.
- **Export:** into a missing, empty, same-name, other-name and non-skill folder. A removed file
  disappears, and `.git` and the licenses stay.
- **Chat:** the four rows of the table above with a fake model, counting paid pictures.
- **By hand:** Claude Code with the exported skill against a temporary copy with a fake model:
  a pfp from a picture, a meme, an NFT the gallery has, and "redo it with…". No money is spent.

## Boundaries

- **Always:** keep the 50 golden prompts byte-identical; say the price before a paid call; refer
  to NFTs only by fingerprint; run lint and tests before a commit.
- **Ask first:** any push, including `fraug-skin`; a real paid picture; a change to the wording
  of a rule; a new dependency.
- **Never:** read, print or ask for the fal key; let the skill tell Claude to approve, save a rule
  or spend unasked; write into the owner's `~/.claude/` or chat app settings; touch a real SKIN.

## Success Criteria

- [x] `make_skin` and `fraugify_meme` use a shared SKIN, with 0 pictures paid for `make_skin`
- [x] The description names profile pictures, memes, NFTs and uploaded pictures
- [x] `SKILL.md` is at most 120 lines, and making a picture comes before everything else
- [x] Every command, chat tool and path in the skill exists (tests)
- [x] The robot's skill has no word about fraug's character and no fraug pictures
- [x] `rules.md` has every collection's rules
- [x] Exporting into another repo or another skill's folder changes nothing and says why
- [x] `fraug skill --check` passes right after an export and fails after a rule changes
- [x] No rule's wording changed; golden prompts are byte-identical
- [x] The four hand checks work on a temporary copy; $0.00 spent
- [x] `fraug-skin` is exported and committed on its own `v2` branch, not pushed

## Out of Scope (Deferred)

- **Making pictures from Claude in a browser or on a phone:** needs a hosted service, which changes
  how keys and spending work.
- **A one-click plugin** that installs the skill and connects the chat tools together: after V2.
- **Approving from chat:** approval stays a person's click on the page.
- **Scaffolding a new character's files, and the fork guide:** `fork-kit`.
- **Publishing automatically from CI.**

## Decisions (2026-12-15)

The owner took all four recommendations.

1. **Chat returns the shared SKIN free.** `regen_skin` makes another one, and that's paid.
2. **A fork's skill is `<name>-skin`** unless `character.toml` says otherwise. Ours stays
   `fraug-skin`.
3. **fraug's history and example pairs live in `character/skill/`**, so a fork that replaces
   `character/` doesn't publish them.
4. **Only making pictures loads every time.** Setup, reviewing and contributing are references.
