# fraug

**fraugs** are handmade clay frogs. This repo is the tool that makes them and the archive of
what it made:

- **SKINs**: a fraug that absorbed one NFT figure from a Cardano collection (policy
  `e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b`), one per NFT, in
  [`gallery/`](gallery/) as `<asset1 fingerprint>.webp` (1024x1024).
- **Meme mode**: drop in a meme and get it back with fraugs in place of its people.

The how-to, lingo and house-style rules are packaged as a Claude Code skill:
**[fraug-skin](https://github.com/sma11world/fraug-skin)**.

## Run it

Python 3.11.

```sh
make setup
make init CAP=20      # required: your monthly cap in USD, then your fal key (hidden input)
make check-init       # says Ready, or what's missing
make run              # http://127.0.0.1:8765
```

`make init` keeps everything on your machine: the cap in `data/settings.json`, your own
[fal key](https://fal.ai/dashboard/keys) in `.env`. Both are gitignored and readable only by
you. Nothing is shared between contributors. Every command that spends refuses to start until
init has run, and every run that would pass your cap is refused. Change the cap any time with
`make init CAP=…`.

The page answers only on this machine, so other websites can't spend through it.

| Command | Cost | What it does |
|---|---|---|
| `make init CAP=20` | free | Your local settings (required first) |
| `make add-collection` | free | Add an NFT collection, step by step (see below) |
| `make run` | per click | The page: SKIN, Meme and REVIEW tabs |
| `make mcp` | per request | fraug inside a chat app (see below) |
| `make batch N=20` | ~N x $0.04 | SKINs for random NFTs not yet in `gallery/` |
| `make gallery` | free | Approved PNGs to `gallery/*.webp` |
| `make check-gallery` | free | What CI checks on a PR |
| `make rules` | free | What keeps getting rejected, to `playbook/report.md` (local) |
| `make skill` | free | Re-export the fraug-skin skill from the rules in code |
| `make test` / `make lint` | free | Tests never reach the network |

## Use it from a chat app

fraug also runs as an [MCP](https://modelcontextprotocol.io) server, so you can make SKINs and
fraugify memes by asking in Claude Desktop, Claude Code or any MCP client, without the page:
"make a SKIN for asset1…", "regen it with more frog", "fraugify ~/Desktop/meme.png as asset1…".
It runs on your machine with your own fal key and cap, exactly like the page.

Claude Code:

```sh
claude mcp add fraug -- /path/to/fraug/.venv/bin/python -m fraug.mcp_server
```

Claude Desktop (Settings → Developer → Edit Config, then restart it):

```json
{"mcpServers": {"fraug": {"command": "/path/to/fraug/.venv/bin/python",
                          "args": ["-m", "fraug.mcp_server"]}}}
```

It starts even before `make init`: ask it to start and it calls `init`, which checks your fal
setup and walks you through it if anything is missing. The other tools refuse until `init` has
run. Never paste your fal key into the chat; `make init` asks for it with hidden input.

The chat tools work on the active collection (see [Add a collection](#add-a-collection)).
Single NFTs from other policies and plain uploads work on the page, not in chat yet.

| Tool | Cost | What it does |
|---|---|---|
| `init()` | free | Call first: fal setup steps, the tools and their cost, how to keep a try |
| `make_skin(asset, note?)` | 1 image, free if approved | A SKIN for an NFT: asset1…, unit hex or name hex |
| `regen_skin(asset, note?)` | 1 image | A fresh try, with an optional note |
| `fraugify_meme(image_path, asset?, note?)` | tries per run (3) | Every person becomes the asset's SKIN if it has one generated, else the plain green fraug |
| `spend()` | free | This month's spend, cap and what's left |

New tries land in `library/` like the page's; approve keepers on the REVIEW tab.

## Contribute SKINs

1. Make and approve SKINs on the page (REVIEW tab, **♥ Approve**). Approving writes
   `gallery/<fp>.webp` and the entry in `picks/approved.json`.
2. `make check-gallery` says `gallery OK`.
3. Open a PR with only those files. CI checks that each name is a fingerprint listed in
   `picks/fingerprints.txt`, the size and the picks entry, and never allows a SKIN to be
   deleted. Replacing one needs a reason in the PR description.

NFTs are referred to only by asset fingerprint: never by a readable name, in files, commits
or PRs.

## Add a collection

fraug works on one Cardano NFT collection at a time. The first one is policy `e97a1f…210b`.
Adding another takes one input, the policy ID, and every step is checked before the next:

```sh
make add-collection                        # asks for the policy ID, checks it, asks before writing
make add-collection POLICY=<hex> YES=1     # the same checks with no prompts (ACTIVATE=1 to switch)
make collections                           # list them; * marks the active one
make use-collection SLUG=<slug>            # switch the page, batch and chat tools to it
```

What it checks: the ID is 56 hex characters (an asset unit is turned into its policy only after
you say yes; an `asset1…` fingerprint can't be), the policy isn't added yet, and the policy has
assets on-chain (read-only Koios lookup, at most 100,000). It shows a summary and writes nothing
until you say yes (the default is no).

A collection is named by the first 8 characters of its policy (its slug). It's never typed, so
it can't carry a readable name. Its files:

| Path | What |
|---|---|
| `collections/<slug>.json` | policy, slug, asset count, date added |
| `picks/<slug>/fingerprints.txt` | its fingerprints, which CI checks gallery files against |
| `picks/<slug>/approved.json` | which try was approved for each SKIN |
| `gallery/<slug>/<fp>.webp` | approved SKINs |

To share one, make and approve a few SKINs, run `make check-gallery`, then open a PR with
those paths. New collections get the general SKIN rules; the trait rules were tuned on the
first collection.

Rule ideas go in a PR that edits `src/fraug/playbook.py` and `playbook/skins.md`, with
approved and rejected examples.

## Not affiliated

Fan-made derivative art. Not affiliated with or endorsed by the NFT collection's creators. It
makes no claims about them and asks no payment. Image generation runs on your own fal key at
your own cost.

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
