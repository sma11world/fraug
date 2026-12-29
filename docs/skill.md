# The chat skill

`make skill` writes the skill people install, so Claude can make the character for them: how to make
a picture in a chat, setup, the rules, the reviewer's guide and the words. Every character gets a
complete one from generic text (`src/fraug/skill/templates/`) and its own rules. These files add to
it, and each is optional:

| File | Adds |
|---|---|
| `character/skill/about.md` | A part of the skill's README |
| `character/skill/reviewing.md` | What to check on this character |
| `character/skill/history.md` | How its rules were learned |
| `character/skill/examples/<key>-bad.webp`, `<key>-good.webp` | Pairs of the same NFT, rejected and approved |

Its name is the character's with `-skin` after it, unless `character.toml` has `[skill] name`.
`[skill] home` is where you publish it; the skill's install steps need it.

It's written into a new folder next to this project, or over the same skill, and never committed for
you. Run it again after rules change, then commit that repo.
`make skill CHECK=1` says whether it's up to date.
