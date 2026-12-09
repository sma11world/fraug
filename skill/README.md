# fraug-skin

A Claude Code skill for making **SKINs**: fraugs (clay frogs) that absorbed an NFT figure
from one Cardano collection. It holds the house-style rules, the lingo, and how to use the tool, run the review and
contribute to the shared gallery.

![fraug](assets/fraug-original.png)

## Install

```sh
git clone {skill_url} ~/.claude/skills/fraug-skin
```

Then ask Claude Code something like "set up fraug", "make a SKIN for asset1…" or "what does set
aside mean?". The tool itself lives in {project}. The skill starts with a required setup step:
your own fal key and your own monthly cap, saved only on your machine (`make init`).

## What's here

- `SKILL.md`: setup (`make init`), making, reviewing and contributing SKINs
- `references/lingo.md`: every word the page and the process use
- `references/rules.md`: the house style, generated from the tool's code
- `references/playbook.md`: how the rules were learned from thousands of reviews

## Changing the rules

The rules are generated from the tool (`make skill`), so propose changes there: see
"Proposing a rule" in `SKILL.md`. Fixes to the wording of `SKILL.md` or `lingo.md` are welcome
here.

## Not affiliated

Fan-made derivative art. Not affiliated with or endorsed by the NFT collection's creators. It
makes no claims about them and asks no payment. NFTs are referred to only by asset fingerprint. Image generation runs on your own fal key at your own cost.

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
