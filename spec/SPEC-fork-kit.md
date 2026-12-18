# Spec: fork-kit — V2

Status: implemented and accepted 2026-12-15 (decisions below). Module 8 of 8 in `capability-map.md`, the last
one (depends on `pack-format`, `teach`, `skill` and `gallery`, all implemented on branch `v2`).

## Objective

Someone with a character of their own, a snake or a brand mascot, gets from nothing to their first
picture without reading the code, and then has everything fraug has: the page, chat, teaching, a
gallery and a skill to publish.

**Users:** an artist or an NFT project with a character; a company with a mascot and no NFTs; and
later, all of them when the engine improves.

What happens today (checked on a throwaway clone, 2026-12-15, with `character/` replaced by the
robot test character, as the README says to do):

- **The commands work.** `check-character`, `collections`, `check-gallery`, `teach list` and
  `skill` all ran for the robot. The architecture holds; what's missing is the way in.
- **The tests don't.** 46 fail and 11 can't start, because they test fraug's own rules, words and
  first collection. A new project's CI is red on its first day.
- **CI calls the fork a disaster.** Compared with `main`, it reports 3,142 lost SKINs.
- **Updates leak fraug into the fork.** Merging a newer fraug put a fraug SKIN and a change to
  fraug's rules into the robot's `character/`, with no conflict and no warning.
- **A character needs an NFT collection.** Without one `check-character` refuses it, and the page
  and the skill don't start. A mascot has no policy ID to give.
- **You write the files by hand.** There is an example, but no starter. The main prompt is required
  and has no default, and fraug's is full of frog.
- **It carries fraug along.** 150 MB of fraug's pictures, a README about fraug, an art license that
  credits "fraug", and `home` pointing at fraug's repo. The engine itself is 1 MB.

After this module:

1. `fraug new-character` asks a few questions and makes a complete, valid project.
2. Its tests and CI pass at once, and nothing in it is about fraug's character.
3. `fraug update` brings in engine improvements and never touches the character.
4. The guide goes from an idea to a published skill, in order, saying what costs money.

## Making a character

```
fraug new-character ../robo
```

It asks, or takes as options:

| Question | Option | Needed |
|---|---|---|
| Name, e.g. "robo" | `--name` | yes |
| One line on what it is: "a small tin wind-up robot" | `--description` | yes |
| 1 to 4 pictures of it | `--picture` (repeatable) | yes |
| A Cardano policy ID | `--policy` | no: it can be added later |
| Where you'll publish it | `--home` | no |

It shows a summary and what will be written, and asks before writing (`--yes` skips the question).
It writes **a new folder**, never the one it runs from:

```
robo/
  character/          your character: character.toml, prompts.toml, rules.toml, refs/
  src/ tests/ docs/   the engine, its tests and its guides, unchanged
  Makefile pyproject.toml config.json .github/ .gitignore .env.example LICENSE
  README.md           a short one about your character, with the next steps
```

- It is a new git repo with one first commit and no fraug history. A git remote named `fraug` points
  at the engine's home, for updates.
- It copies the files git knows about, so never `.env`, `data/`, `library/` or anyone's pictures.
- `LICENSE` (MIT) is kept, as its terms require. There is no art license: choosing one is up to the
  character's owner, and the README says so.
- It refuses a folder that already has something in it, and a failure leaves no half-made project.
- It's free and offline, except for the read-only lookup of a policy ID, if one is given.

### The starter files

`prompts.toml` starts with a neutral main prompt built from the name and description: keep the
character's head, face and material from image 1, and take only costume, colors, props and backdrop
from the figure. `rules.toml` starts with a few rules that hold for any character (one character,
flat backdrop, no text that isn't in the figure) and four redo reasons: doesn't look like the
character, background, invented details, other. Each file says in comments what to change first.

The starter is a beginning, not a trained style. The guide says so: fraug's own rules came from
reviewing more than 1,600 SKINs.

## A character without a collection

`default_collection` and `collections/` become optional. Without them:

| Part | Behavior |
|---|---|
| Pictures and memes, on the page and in chat | Work |
| An NFT by its full unit hex | Works, as any NFT outside a collection does today |
| Fingerprints and **Random** | The page hides **Random**; a fingerprint is answered with "add a collection first, or use the full unit hex" |
| `batch`, `fingerprints`, `teach` | Say there's no collection yet and name `fraug add-collection` |
| `gallery`, `check-gallery`, CI | Nothing to check: OK |
| The skill | Leaves out sharing in a gallery and teaching traits |

`fraug add-collection` later makes the first one the default. For fraug nothing changes.

## Tests that travel

Tests are split by what they're about:

- **`tests/`: the engine.** They use made-up characters in `tests/fixtures/` and pass whatever is in
  `character/`.
- **`character/tests/`: this character.** For fraug: the golden prompts, its rules and words, its
  first collection, and the list of words that may never be published. They leave with
  `character/`. A new character starts with one test: its files are valid and its skill builds.

`make test` runs both. No test is dropped: every one of today's names is in one of the two places.

## Is it ready? `fraug check-character`

It already lists what is invalid. It will also build every prompt and the skill, then print notes
that don't fail: no redo reasons, a reference picture under 512 pixels, rules still exactly the
starter's, no `home`. It stays free and offline.

## Getting engine updates

```
git fetch fraug
fraug update fraug/main
```

`fraug update` replaces the engine's own paths (`src/`, `tests/`, `docs/`, `Makefile`,
`pyproject.toml`, `.github/`) with that version's, including files it removed, and leaves the change
staged for you to look at and commit. It never touches `character/`, `config.json`, `README.md` or
anything git ignores. It refuses if those engine paths have uncommitted changes. It then says
whether the character is still valid under the new version.

This replaces `git merge`, which is what leaks. The list of engine paths lives in one place, used by
both `new-character` and `update`.

## The guide

`docs/` gets the parts of the README that aren't about fraug: running it, chat, collections,
teaching, the skill. New: `docs/your-own-character.md`, in this order:

1. Make the project (free). 2. Your key and cap. 3. First picture (about $0.04) and first meme
(about $0.12). 4. Fix the prompt and rules from what you see. 5. Add a collection, if you have one.
6. Review and teach. 7. Publish the repo and the skill.

Prices are given as "pictures × the price in `config.json`", with today's figures as the example.
fraug's README keeps what is about fraug, and links to `docs/`.

## Words that assume fraug

- The page's title and heading say "<name> input <name> output". The tool and its commands stay "fraug".
- `character.toml` gains optional `article` and `plural`, so chat and the skill can say "an owl" and
  "foxes". By default the article follows the first letter and the plural adds "s".

## Tech Stack

Python 3.11, git, the standard library. No new dependency.

## Commands

```
fraug new-character DIR [--name … --description … --picture … --policy … --home … --yes]
fraug update REF
fraug check-character
make lint test
```

## Project Structure

```
src/fraug/kit/__init__.py     ENGINE_PATHS; make_project(); update()
src/fraug/kit/__main__.py     the two commands
src/fraug/kit/starter/        character files and README for a new project
src/fraug/character.py        no collection; article and plural; notes
docs/                         guides for any character
character/tests/              fraug's own tests
tests/fixtures/characters/    robot (a collection), mascot (none)
```

`kit` imports the character, `sources` (the policy lookup) and `skill`. Nothing imports `kit`.

## Code Style

```python
def make_project(dest: Path, answers: Answers, *, source: Path = ROOT) -> Path:
    """A new project at dest. Built next to it and renamed in, so a failure leaves nothing."""
```

## Testing Strategy

- **End to end:** make a project with and without a collection in a temporary folder, then run its
  own lint, tests and `check-gallery` there. CI runs this as its own step (`make test-kit`): inside the
  normal suite, each new project would make another one, without end.
- **Update:** a project made from one version, updated to another that changes, adds and removes
  engine files and changes fraug's character. The character's files stay byte-identical.
- **No fraug left:** the check the robot's skill already has, over every file outside the engine.
- **By hand:** the page and chat for a new mascot, in a real browser, with a fake model.

## Boundaries

- **Always:** keep fraug's golden prompts byte-identical and its 3,142 SKINs untouched; write only
  into a new folder; say what costs money before it does.
- **Ask first:** a paid picture; pushing anything; creating a GitHub repo; a new dependency.
- **Never:** copy `.env`, `data/` or `library/`; change `character/` in an update; let
  `new-character` write into the project it runs from.

## Success Criteria

- [x] From a fresh clone to a valid project takes one command and at most five answers
- [x] The new project's lint, tests and `check-gallery` pass, with and without a collection
- [x] Nothing outside the engine mentions fraug's character, policy, pictures or repo, except the
      `fraug` git remote and the MIT license
- [x] The new project is under 5 MB plus the character's own pictures
- [x] A character without a collection makes a picture and a meme on the page and in chat (fake model)
- [x] `fraug update` brings in changed, new and removed engine files, and `character/` is
      byte-identical afterwards
- [x] Every test name of today is in `tests/` or `character/tests/`, or its removal is explained
- [x] fraug itself: golden prompts, SKINs, page state and exported skill are unchanged, apart from
      the page's heading and the doc links
- [x] Every command and path the guide names exists (tested, like the skill's)
- [x] $0.00 spent

## Out of Scope (Deferred)

- **The V2 cutover** (pushing, replacing `main`, publishing `fraug-skin`): the next step after this
  module, with its own short plan.
- **Creating the GitHub repo for you**, a template-repo button, or a project website.
- **Several characters in one project.** One repo, one character (decision 5 in the map).
- **A trained starter style**, or tools that write the main prompt from pictures.
- **Other chains.**

## Decisions (2026-12-15)

The owner took all four recommendations.

1. **A new folder**, not a replaced `character/` in a GitHub fork.
2. **A character may have no NFT collection.**
3. **Projects get engine updates with `fraug update`**, never by merging.
4. **fraug's own tests live in `character/tests/`.**
