# <<name>>

<<name>> is <<description>>. This project turns any picture or NFT into <<name>>, as a profile
picture or in a meme, on your own computer with your own [fal.ai](https://fal.ai) account.

## Start

You need a Mac or Linux computer and Python 3.11.

```sh
make setup
.venv/bin/fraug init --cap 20     # your monthly limit in dollars; asks for your fal key
.venv/bin/fraug run               # http://127.0.0.1:8765
```

Nothing is paid until you press a button that makes pictures.

## Make it yours

The guide, [your own character](docs/your-own-character.md), goes from here to a published character
and chat skill, step by step. The files to change are in `character/`:

| File | Holds |
|---|---|
| `character.toml` | name, description, reference pictures |
| `prompts.toml` | what the image model is told: change this first |
| `rules.toml` | rules for every picture, and the reasons for a redo |

`.venv/bin/fraug check-character` says whether they're valid and what's still missing.

The rest is the engine, made with the fraug tool. `.venv/bin/fraug update fraug/main` brings in a
newer one and never touches `character/`.

## License

The code is MIT (`LICENSE`). The pictures of <<name>> are yours: no license for them is given here.
Say in this file what others may do with them.
