# fraug

**fraugs** are handmade clay frogs. This repo is the tool that makes them and the archive of
what it made:

- **SKINs**: a fraug that absorbed one NFT figure from a Cardano collection (policy
  `e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b`), one per NFT, in
  [its gallery](character/collections/e97a1fdf/gallery/) as `<asset1 fingerprint>.webp`
  (1024x1024).
- **Meme mode**: drop in a meme and get it back with fraugs in place of its people.

**In a chat:** install the skill, **[fraug-skin](https://github.com/sma11world/fraug-skin)**, and
ask Claude for a fraug.

**For your own character:** the tool isn't tied to fraug. One command makes a project for yours:
[your own character](docs/your-own-character.md).

## Run it

You need a Mac or Linux computer, Python 3.11 and your own [fal.ai](https://fal.ai) account.

```sh
make setup
make init CAP=20      # required: your monthly cap in USD, then your fal key (hidden input)
make run              # http://127.0.0.1:8765
```

Your key and cap stay on your machine, and every run that would pass the cap is refused. A picture
costs about $0.04. [Running it](docs/running.md) has the details and every command.

## Guides

- [Your own character](docs/your-own-character.md): from an idea to a published chat skill
- [Running it](docs/running.md) and [in a chat app](docs/chat.md)
- [Collections](docs/collections.md): add one, and share SKINs
- [Teaching](docs/teaching.md): when a trait keeps coming out wrong
- [The chat skill](docs/skill.md)

## Contribute

- **SKINs:** make and approve them, then open a pull request: [how](docs/collections.md#contribute-skins).
- **Rules:** for a trait or for every fraug: [how](docs/teaching.md#share-rules).
- **The engine:** it works for any character, so nothing about fraug goes in `src/`, `tests/` or
  `docs/`. What is fraug's is in `character/`, with its own tests.

## If you used fraug before December 2026

- In your chat app's settings, replace `python -m fraug.mcp_server` with `fraug mcp`
  ([the whole line](docs/chat.md)).
- The local cache `data/nft/` is no longer read and can be deleted. Your full-size approved PNGs now
  go to `collection/skins/<slug>/`.

## Not affiliated

Fan-made derivative art. Not affiliated with or endorsed by the NFT collection's creators. It
makes no claims about them and asks no payment. Image generation runs on your own fal key at
your own cost.

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
