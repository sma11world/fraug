# Running it

You need a Mac or Linux computer, Python 3.11 and your own [fal.ai](https://fal.ai) account.

```sh
make setup
make init CAP=20      # required: your monthly cap in USD, then your fal key (hidden input)
make check-init       # says Ready, or what's missing
make run              # http://127.0.0.1:8765
```

`make init` keeps everything on your machine: the cap in `data/settings.json`, your own
[fal key](https://fal.ai/dashboard/keys) in `.env`. Both are ignored by git and readable only by
you. Nothing is shared between contributors. Every command that spends refuses to start until init
has run, and every run that would pass your cap is refused. Change the cap any time with
`make init CAP=…`.

The page answers only on this machine, so other websites can't spend through it.

## What it costs

A run costs its number of pictures times the price of one, which is in `config.json`. Today that's
$0.04: a profile picture is 1 picture ($0.04) and a meme is 3 ($0.12). The page's buttons say what
they cost before you press them.

## Commands

| Command | Cost | What it does |
|---|---|---|
| `make init CAP=20` | free | Your local settings (required first) |
| `make run` | per click | The page: SKIN, Meme and REVIEW tabs, and `/teach` |
| `make mcp` | per request | The tools inside a [chat app](chat.md) |
| `make batch N=20` | N pictures | SKINs for random NFTs of the collection that don't have one |
| `make check-character` | free | What is wrong with `character/`, or still missing |
| `make add-collection` | free | Add an [NFT collection](collections.md), step by step |
| `make gallery` | free | Share approved SKINs the gallery doesn't have yet |
| `make check-gallery` | free | What CI checks on a pull request |
| `make rules` | free | Which traits keep failing, to `playbook/report.md` (local) |
| `.venv/bin/fraug teach list` | free | The traits that need a rule ([teaching](teaching.md)) |
| `make skill` | free | Write the [chat skill](skill.md) (`CHECK=1`: only say whether it's up to date) |
| `make new-character DIR=../robo` | free | A new project for [your own character](your-own-character.md) |
| `.venv/bin/fraug update` | free | A newer engine in a project made that way |
| `make test` / `make lint` | free | Tests never reach the network |
| `make test-kit` | free | After changing the engine: a new character's project still passes its own tests |

Each `make` target is a shortcut for one `fraug` command: `make run` is `fraug run`, and
`make init CAP=20` is `fraug init --cap 20`. `.venv/bin/fraug --help` lists them all.
