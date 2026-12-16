# Spec: fraug — V2 (as built)

Status: implemented. This describes what exists. The reasons, module by module, are in
[`spec/`](spec/capability-map.md); V1 is at the git tag `v1`. A change gets its own delta spec
(`SPEC-<change>.md`) first, and this file is updated after it ships.

## Objective

fraug turns a picture, an NFT or a meme into a character: a **profile picture** ("SKIN": the
character wearing one figure's look) or the **same meme** with the character in place of its people.

- **In a chat**: people install the skill (`fraug-skin`) and ask Claude.
- **On a local page**: make, review, approve and teach.
- **As a harness**: one command makes a project for another character, and the engine stays the same.

This repo is the engine, one character (fraug, a clay frog) and its archive: 3,142 approved SKINs of
one Cardano collection, each named by asset fingerprint. Everyone uses their own fal key and their
own monthly cap. Nothing is shared except what's contributed by pull request.

## Structure

```
src/fraug/           the engine: knows no character
  character.py         reads and checks a character folder
  sources/             Cardano NFTs, collections, uploaded pictures (read-only)
  engine/              prompt → model → library; settings, cap and ledger
  surfaces/            studio (one flow) under the page, chat tools (MCP) and batch
  teach/               review evidence → a trait's rule; Claude's first look
  gallery/             approved SKINs and what CI checks
  skill/               the chat skill, written from templates and the character
  kit/                 new-character, check-character, update
character/           this character: words, prompts, rules, pictures, collections, its own tests
tests/               the engine's tests, with made-up characters
docs/                guides that hold for every character
spec/ tasks/         the module specs, and the plans they were built from
library/ data/ …     on each person's computer only, ignored by git
```

Imports go one way, and `tests/test_boundaries.py` checks it: page → app → desk and teach → studio →
engine. Only the engine calls the image model. The gallery and the skill know nothing of the page,
and nothing imports the kit.

## Tech stack

Python 3.11, setuptools, `fal-client`, `httpx`, `python-dotenv`, `pillow`, `tomli-w`; `pytest` and
`ruff` for development. Plain HTML for the pages. The model and its price are in `config.json`.

## Commands

`fraug --help` lists every command, and [docs/running.md](docs/running.md) says what each one costs.
Before a commit: `make lint test check-gallery`, and `make test-kit` after changing the engine.

## Code style

A module's docstring says what it's for; comments say why. Frozen dataclasses for values, keyword-only
arguments for anything that could be mixed up, errors that name the file. Ruff, 100 columns. Words
people read are plain and short.

## Testing

Tests never reach the network: the model and the chain are fake, and a guard blocks the rest. The
engine's tests use made-up characters, so they pass in every project. A character's own tests are in
`character/tests/`; fraug's pin its 50 golden prompts byte for byte. CI runs lint, tests, two newly
made projects and the gallery check on every pull request.

## Boundaries

- **Always:** refuse a paid call before setup or past the cap; keep the page on 127.0.0.1; name NFTs
  only by fingerprint or hex; keep tests offline; keep the character out of the engine.
- **Ask first:** anything that spends; new dependencies; the model or price; CI; the wording of rules
  and prompts, which also changes the skill.
- **Never:** commit `.env`, `data/`, `library/` or a key; ask for a key in chat; delete a shared SKIN;
  let a command save a rule without a person; claim affiliation with an NFT collection's creators.

## Known limits

- Cardano is the only chain; pictures from anywhere else are uploaded.
- One character per project, and one active collection at a time.
- The tool runs on the person's own computer (Mac or Linux), so not from Claude in a browser or phone.

## Deferred (V3)

Rules by trait category, other chains, a hosted version, a directory of characters, video, and
choosing a new image model.
