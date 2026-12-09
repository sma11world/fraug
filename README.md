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
| `make run` | per click | The page: SKIN, Meme and REVIEW tabs |
| `make batch N=20` | ~N x $0.04 | SKINs for random NFTs not yet in `gallery/` |
| `make gallery` | free | Approved PNGs to `gallery/*.webp` |
| `make check-gallery` | free | What CI checks on a PR |
| `make rules` | free | What keeps getting rejected, to `playbook/report.md` (local) |
| `make skill` | free | Re-export the fraug-skin skill from the rules in code |
| `make test` / `make lint` | free | Tests never reach the network |

## Contribute SKINs

1. Make and approve SKINs on the page (REVIEW tab, **♥ Approve**). Approving writes
   `gallery/<fp>.webp` and the entry in `picks/approved.json`.
2. `make check-gallery` says `gallery OK`.
3. Open a PR with only those files. CI checks that each name is a fingerprint listed in
   `picks/fingerprints.txt`, the size and the picks entry, and never allows a SKIN to be
   deleted. Replacing one needs a reason in the PR description.

NFTs are referred to only by asset fingerprint: never by a readable name, in files, commits
or PRs.

Rule ideas go in a PR that edits `src/fraug/playbook.py` and `playbook/skins.md`, with
approved and rejected examples.

## Not affiliated

Fan-made derivative art. Not affiliated with or endorsed by the NFT collection's creators. It
makes no claims about them and asks no payment. Image generation runs on your own fal key at
your own cost.

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
