# fraug-skin

A Claude Code skill that turns any character into a **fraug** profile picture (a handmade clay
frog that absorbed the character like a mutation), and that learns what "good" means from the
people who review them.

![fraug](assets/fraug-original.png)

## What makes it different

- **Its rules are learned from rejections and compiled from code.** Every redo in the review
  page records why (ears, eyes, background, not frog enough…). `make rules` turns repeat misses
  into house-style rules, those go into the generator's prompt, and this skill is exported from
  that same code. What Claude reads here is exactly what the image model is told. First-try
  approval went from 26% to 73% with the frog-first prompt, and 92% of later SKINs needed no
  retry.
- **Claude reviews first, and is graded.** Claude looks at every new SKIN at full size, checks
  it against the rules and example pairs, and suggests pass or redo; a person confirms. A blind
  backtest on decisions already made measures how often Claude agrees, and the misses show the
  taste nobody has written down yet. Those become the next rules.
- **Your money and key never pass through Claude.** Your own fal key, typed into your own
  terminal; your own monthly cap, enforced before every paid call.

## Install

```sh
git clone {skill_url} ~/.claude/skills/fraug-skin
```

Then ask Claude Code something like "set up fraug", "make a SKIN for asset1…", "fraug my
picture", "prescreen the new SKINs" or "what does set aside mean?". The tool itself lives in
{project}; the skill finds it or offers to clone it.

## Make your own

- **Your fraug:** drop pictures of your own fraug in `refs/mine/` and every SKIN is built on it.
- **Your NFTs:** the unit hex of any Cardano NFT, or upload any character picture.
- **Your taste:** review, tick reasons, run `make rules`, and propose rules (see `SKILL.md`).

The output is always a fraug PFP. Only the shared collection's SKINs go in the shared gallery;
the rest stay yours, on your machine.

## What's here

- `SKILL.md`: finding and setting up the tool, making, prescreening, reviewing, contributing
- `references/rules.md`: the house style, generated from the tool's code
- `references/reviewing.md`: how Claude judges a SKIN, with calibration notes
- `assets/examples/`: rejected/approved pairs for each common miss
- `references/lingo.md`: every word the page and the process use
- `references/playbook.md`: the history of how the rules were learned

## Changing the rules

The rules are generated from the tool (`make skill`), so propose changes there: see
"Proposing a rule" in `SKILL.md`. Fixes to the wording of `SKILL.md`, `reviewing.md` or
`lingo.md` are welcome here.

## Not affiliated

Fan-made derivative art. Not affiliated with or endorsed by the NFT collection's creators. It
makes no claims about them and asks no payment. NFTs are referred to only by asset fingerprint.
Image generation runs on your own fal key at your own cost.

## License

Code and text: MIT (`LICENSE`). Art: CC BY 4.0, credit "fraug" (`LICENSE-ART.md`).
