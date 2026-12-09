---
name: fraug-skin
description: Make, review and contribute fraug SKINs (clay-frog versions of NFTs from one Cardano collection) with the fraug tool and its house style. Use when someone wants to set up the tool, make a SKIN for an asset1 fingerprint, review or redo SKINs, add approved SKINs to the shared gallery, explain the fraug lingo, or propose a house-style rule.
---

# fraug SKIN

A **SKIN** is a fraug (a handmade clay frog character) that has absorbed one NFT figure like a
mutation: still unmistakably a frog first, wearing the figure's costume. The NFTs all come from
one Cardano collection, policy `e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b`.
The shared archive is a gallery of approved SKINs, one per NFT, named by asset fingerprint.

Two repos:

- **{project}**: the tool (local web page + image model calls), the gallery, the CI check.
  SKINs are made here and PR'd here.
- **{skill}** (this one): setup, the lingo and the house-style rules. It is exported from the
  tool's code (`make skill`), so the rules here are exactly what the generator sends.

Read `references/lingo.md` before talking to the user about the page, and
`references/rules.md` before judging a SKIN.

## Naming rule (always)

Refer to NFTs **only by asset ID**: the `asset1…` fingerprint. Never write an NFT's readable
name, or the collection's name, in chat, commits, PR titles, file names or notes. Hex IDs the
tool shows are fine to paste into the page, but quote fingerprints everywhere else.

## Step 0: setup (required before anything else)

Every session, before making, redoing or batching anything, run in the tool folder:

```sh
make check-init
```

It prints `Ready: …` or says what is missing. If the tool isn't cloned yet, or the check fails
(new clone, settings deleted, key missing), **stop and do setup first**. Nothing that spends
money may run until `make check-init` says Ready.

1. Clone and install: `git clone {project_url}`, `cd fraug`, `make setup` (Python 3.11).
2. **Ask the user** (don't assume):
   - their **monthly spending cap** in USD. The tool refuses any run that would pass it.
     Suggest starting small ($10–20) if they're unsure. Each try costs the price in
     `config.json` (about $0.04), paid by whoever owns the key.
   - how many SKINs `make batch` should make at once (`WORKERS`, default 4).
3. **The fal key is the user's own and never passes through you.** Tell them to create one at
   https://fal.ai/dashboard/keys and then run, in their own terminal:
   `make init CAP=<cap> WORKERS=<n>`. It asks for the key with hidden input. If they'd rather,
   `make init` leaves `FAL_KEY=your-fal-key-here` in `.env` for them to replace in an editor.
   Never ask for the key in chat, never read, print or `cat` `.env`, never put a key in a
   command line.
4. Run `make check-init` and confirm it says Ready.

Settings stay on this machine: the cap in `data/settings.json`, the key in `.env`. Both are
gitignored and readable only by the user. Each contributor has their own key and cap; nothing is
shared. Never commit, copy or upload them. To change the cap later, `make init CAP=<new cap>`
(the key is kept).

Then `make run` and open http://127.0.0.1:8765. The page only answers on this machine.

## Making SKINs

Ask before every command that spends, with the estimate (tries × price).

- **One:** the **SKIN** tab on the page: paste an asset ID (`asset1…` fingerprint, or the hex
  the tool accepts) or press **Random**, then **Fraugify**. One try per press.
- **Many:** `make batch N=20` (about N × $0.04, more with redos). It skips every NFT already in
  `gallery/`, so nobody pays for one the archive has.

## Reviewing

Use the **REVIEW** tab. Judge every image at full size before approving, not from the
thumbnail. Check it against `references/rules.md`: frog head first, big white eyes on top,
flat mouth, mostly green clay, no ears, nose, teeth, whiskers or tags, opaque lenses, a flat
bright backdrop in the figure's color.

- **♥ Approve** locks the pick. It is copied to `collection/skins/<fp>.png` (full size, kept
  local) and `gallery/<fp>.webp` (the shared copy), and recorded in `picks/approved.json`.
- **Redo** with a reason chip (Ears, Nose/muzzle, Teeth/whiskers, Eyes/lenses,
  Glow/background, Not frog enough, Other) adds a targeted fix to the next try.
- **Set aside** parks it; **Rerun all set aside** gives each a fresh try.

## Contributing SKINs to the archive

1. Approve on the page (this writes the WebP and the picks entry), or run `make gallery` for
   PNGs approved earlier.
2. `make check-gallery` must say `gallery OK`.
3. On a branch, commit only `gallery/*.webp` and `picks/approved.json`, then open a PR on
   {project}. Never commit `.env`, `data/`, `library/` or `collection/`. CI checks that each
   file is named by a fingerprint in `picks/fingerprints.txt`, is a 1024x1024 WebP, and has a
   matching picks entry. The maintainer merges what fits the house style. Replacing an
   existing SKIN needs a reason in the PR description.

## Proposing a rule

When the same miss keeps coming back (for example a trait whose SKINs keep needing redos),
`make rules` in the tool writes `playbook/report.md` (local) with retry rates and rule
candidates. To propose a rule, open a PR on {project} that edits `src/fraug/playbook.py` (a
`TRAITS` line for one trait, `GENERAL` for all) and `playbook/skins.md`. Show approved and
rejected examples by fingerprint. Once it's merged, the maintainer re-exports this skill.
