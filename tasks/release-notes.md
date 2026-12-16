# fraug 2.0

fraug now works in a chat, and the tool behind it works for any character.

**New**
- **Ask Claude for a fraug.** The [fraug-skin](https://github.com/sma11world/fraug-skin) skill makes a
  profile picture from any picture or Cardano NFT, or puts fraugs in a meme. Claude says what it
  costs before it makes anything.
- **Make your own character.** `fraug new-character` starts a separate project for yours, with its own
  page, chat tools and skill: [the guide](https://github.com/sma11world/fraug/blob/main/docs/your-own-character.md).
- **Teach it.** When a trait keeps coming out wrong, the new `/teach` page shows the evidence, and you
  write the rule.
- **Add a collection** with one command and a policy ID.

**The same**
- All 3,142 SKINs. They moved from `gallery/` to `character/collections/e97a1fdf/gallery/`.
- Your own fal key and monthly cap, both kept on your computer.

**If you used fraug before**
1. `git pull`, then `make setup`.
2. In your chat app's settings, replace `python -m fraug.mcp_server` with `fraug mcp`
   ([the whole line](https://github.com/sma11world/fraug/blob/main/docs/chat.md)).
3. If you installed the skill, run `git pull` in its folder too.

To go back, use the tag `v1`.
