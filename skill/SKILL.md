---
name: fraug-skin
description: Turn any character into a fraug profile picture (a handmade clay frog that absorbed the character like a mutation) and judge the results. Use when someone wants to set up the fraug tool, make a fraug SKIN from an NFT (an asset1 fingerprint, the unit hex of any Cardano NFT) or from any uploaded character picture, use their own fraug reference pictures, have Claude pre-review SKINs before a person does, review or redo SKINs, add approved SKINs to the shared gallery, explain the fraug lingo, or propose a house-style rule.
---

# fraug SKIN

A **SKIN** is a fraug (a handmade clay frog character) that has absorbed a figure like a
mutation: still unmistakably a frog first, wearing the figure's costume. **The output is always a
fraug profile picture.** What goes in can be:

- an NFT from the shared collection (Cardano policy
  `e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b`), by `asset1…` fingerprint;
- **any other Cardano NFT**, by its full unit hex (policy + asset name);
- **any character picture** (an NFT from another chain, a toy, a drawing), uploaded on the page.

Only the shared collection's SKINs go in the shared gallery. Everything else stays on the
user's machine.

Two repos:

- **{project}**: the tool (local web page + image model calls), the gallery, the CI check.
  SKINs are made here and PR'd here.
- **{skill}** (this one): how to use it, the lingo, the house-style rules and the reviewer's
  guide. It is exported from the tool's code (`make skill`), so the rules here are exactly
  what the generator sends.

Read `references/lingo.md` before talking to the user about the page,
`references/rules.md` before judging a SKIN, and `references/reviewing.md` before Claude's
first look.

## Naming rule (always)

Refer to NFTs **only by asset ID**: the `asset1…` fingerprint. Never write an NFT's readable
name, or the collection's name, in chat, commits, PR titles, file names or notes. Hex IDs the
tool shows are fine to paste into the page, but quote fingerprints everywhere else.

## Step 0: find the tool (every session)

This skill drives the tool in {project}; it does nothing without a clone of it.

1. If the current folder has `src/fraug/` and a `Makefile` with a `check-init` target, that's
   the tool. Otherwise look in the usual places (`~/fraug`, `~/code/fraug`, `~/Documents/fraug`,
   next to this skill's folder) for the same signs.
2. If none is found, **ask** where it is, or whether to clone it. Clone only once they say yes:
   `git clone {project_url}` then `cd fraug && make setup` (needs Python 3.11).
3. In the tool folder run `make check-init`. It prints `Ready: …` or what is missing. Nothing
   that spends money may run until it says Ready.

## Step 1: setup (when check-init isn't Ready)

1. **Ask the user** (don't assume):
   - their **monthly spending cap** in USD. The tool refuses any run that would pass it.
     Suggest starting small ($10–20) if they're unsure. Each try costs the price in
     `config.json` (about $0.04), paid by whoever owns the key.
   - how many SKINs `make batch` should make at once (`WORKERS`, default 4).
2. **The fal key is the user's own and never passes through you.** Tell them to create one at
   https://fal.ai/dashboard/keys and then run, in their own terminal:
   `make init CAP=<cap> WORKERS=<n>`. It asks for the key with hidden input. If they'd rather,
   `make init` leaves `FAL_KEY=your-fal-key-here` in `.env` for them to replace in an editor.
   Never ask for the key in chat, never read, print or `cat` `.env`, never put a key in a
   command line.
3. Run `make check-init` and confirm it says Ready.

Settings stay on this machine: the cap in `data/settings.json`, the key in `.env`. Both are
gitignored and readable only by the user. Each contributor has their own key and cap; nothing is
shared. To change the cap later, `make init CAP=<new cap>` (the key is kept).

Then `make run` and open http://127.0.0.1:8765. The page only answers on this machine.

## Make it yours

- **Your own fraug.** Put 1–4 pictures of *your* fraug in `refs/mine/` (PNG, JPEG or WebP;
  gitignored). They replace the shared reference for every SKIN and meme. Before using them,
  look at each one: it must clearly be a fraug (wide flat clay frog head, big round white eyes
  on top, long flat mouth). If one isn't, say so; the generator treats image 1 as "the fraug".
  Restart `make run` after changing them. SKINs made with your own fraug can still go in the
  shared gallery if they meet the house style.
- **Your own NFTs.** In the SKIN tab, paste the unit hex of any Cardano NFT (policy + name
  hex). Its traits are read from its metadata, whatever the collection calls them.
- **Any picture.** In the SKIN tab, **Upload any character picture**. No traits, no chain.
- Approved SKINs of your own NFTs and uploads go to `collection/mine/` and never to `gallery/`.

## Making SKINs

Ask before every command that spends, with the estimate (tries × price).

- **One:** the **SKIN** tab: paste an asset ID or press **Random** (shared collection only),
  or upload a picture, then **Fraugify**. One try per press.
- **Many:** `make batch N=20` (about N × $0.04, more with redos), shared collection only. It
  skips every NFT already in `gallery/`, so nobody pays for one the archive has.

## From chat, without the page (MCP)

If the person's client has the fraug MCP tools (`make_skin`, `regen_skin`, `fraugify_meme`,
`spend`), use them instead of the page: "regen with more frog" is `regen_skin` with that note.
`fraugify_meme` uses the asset's generated SKIN as the fraug, or the plain green fraug when it
has none. Same rule as everywhere: say the cost and ask before each paid call. Not set up yet:
README, "Use it from a chat app".

## Claude's first look (prescreen)

Claude can look at every new SKIN before a person does, so the person only confirms. It is
free: nothing calls a model, Claude reads the images itself.

1. `make prescreen` (or `N=50`) prints one JSON line per SKIN waiting: the figure image, the
   tries of its newest run, its traits and the trait rules they trigger.
2. For each, follow `references/reviewing.md`: open the figure and every try at full size
   with the Read tool, check them against `references/rules.md` and the example pairs in
   `assets/examples/`, then record one verdict:
   `.venv/bin/python -m fraug.prescreen record <item> --run <n> --try <best try> --verdict pass`
   or `--verdict redo --reasons eyes,background --note "clear lenses show eyes behind"`.
   Reasons are the chip keys: ears, muzzle, teeth, eyes, background, frog, other.
3. Tell the user how many you passed and which you'd redo and why, then send them to the
   REVIEW tab. Your redo verdicts show there with the card pre-marked and the chips ticked;
   they still press the button. **Never approve, redo or spend on your own.**
4. `make prescreen-score` shows how often your verdicts matched what the person then decided.
   Read the `misses` and look at those images again: that is how you learn this person's eye.

**Backtest before trusting it.** To measure agreement right away on SKINs already decided:
`.venv/bin/python -m fraug.prescreen list --backtest 20 --since <date of the newest playbook
version>` lists decided runs with the decision hidden. Judge them the same way, record each
with `--backtest`, then `... score --backtest`. Use `--since`: decisions made before a rule
existed will disagree with the rule.

## Reviewing (the person)

Use the **REVIEW** tab. Judge every image at full size before approving, not from the
thumbnail.

- **♥ Approve** locks the pick. Shared-collection SKINs are copied to
  `collection/skins/<fp>.png` and `gallery/<fp>.webp` and recorded in `picks/approved.json`;
  other SKINs go to `collection/mine/`.
- **Redo** with a reason chip (Ears, Nose/muzzle, Teeth/whiskers, Eyes/lenses,
  Glow/background, Not frog enough, Other) adds a targeted fix to the next try.
- **Set aside** parks it; **Rerun all set aside** gives each a fresh try.

## Contributing SKINs to the archive

1. Approve on the page (this writes the WebP and the picks entry), or run `make gallery` for
   PNGs approved earlier.
2. `make check-gallery` must say `gallery OK`.
3. On a branch, commit only `gallery/*.webp` and `picks/approved.json`, then open a PR on
   {project}. Never commit `.env`, `data/`, `library/`, `collection/` or `refs/mine/`. In the
   PR description give how many SKINs it adds and, if you prescreened, the
   `make prescreen-score` agreement line. CI checks that each file is named by a fingerprint
   in `picks/fingerprints.txt`, is a 1024x1024 WebP, and has a matching picks entry. The
   maintainer merges what fits the house style. Replacing an existing SKIN needs a reason.

## Proposing a rule

When the same miss keeps coming back (a trait whose SKINs keep needing redos, or a prescreen
miss that repeats), `make rules` in the tool writes `playbook/report.md` (local) with retry
rates and rule candidates. To propose a rule, open a PR on {project} that edits
`src/fraug/playbook.py` (a `TRAITS` line for one trait, `GENERAL` for all) and
`playbook/skins.md`. Show approved and rejected examples by fingerprint. Once it's merged, the
maintainer re-exports this skill.

## Troubleshooting

| What you see | What to do |
|---|---|
| `make check-init` isn't Ready | Step 1. A new clone or a deleted `data/` needs `make init` again. |
| "would pass your monthly cap" (402) | The cap stopped it. Wait for next month or `make init CAP=<higher>` if the user says so. |
| "Couldn't reach the blockchain or IPFS" | Public servers rate-limit. Wait a minute and retry. Before a big batch, `.venv/bin/python -m fraug.batch 50 --prefetch` caches images slowly (free). |
| "That asset isn't in the collection" | An `asset1…` fingerprint only works for the shared collection. For other Cardano NFTs paste the full unit hex. |
| "has no image metadata on-chain" | That NFT's image isn't in standard metadata. Save the image and use **Upload any character picture**. |
| `make check-gallery` fails | Its lines say which file and why; `make gallery` rewrites WebPs, `make fingerprints` refreshes the list. Only shared-collection SKINs belong in `gallery/`. |
| Page says "Requests must come from the fraug page" | Use the page at 127.0.0.1:8765 itself; other sites can't spend through it on purpose. |
