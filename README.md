# fraug

**fraugs** are handmade clay frogs. This repo is the tool that makes them, and all 3,220 it has made
so far. See them at **[sma11world.github.io/fraug-skin](https://sma11world.github.io/fraug-skin/)**.

<img src="character/refs/fraug-original.png" width="320" alt="fraug, a green clay frog with big white eyes">

- **SKINs**: a fraug that absorbed one pfp figure, one per pfp, in
  [the gallery](character/collections/e97a1fdf/gallery/) as `<asset1 fingerprint>.webp`
  (1024x1024).
- **Meme mode**: drop in a meme and get it back with fraugs in place of its people.

## Which one do you want?

- **fraug wearing your collection:** [add the collection](docs/collections.md), approve SKINs on the
  page and open a pull request. No traits on-chain?
  [Write them in one file](docs/collections.md#when-a-collection-has-no-traits).
- **Your own character, in your own style:** don't fork this one.
  [Start your own project](docs/your-own-character.md) with one command; it can become its own
  chat skill.

**In a chat:** install the skill, **[fraug-skin](https://github.com/sma11world/fraug-skin)**, and
ask Claude for a fraug.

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

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
