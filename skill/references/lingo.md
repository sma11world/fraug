# Lingo

| Word | Means |
|---|---|
| **fraug** | The character: a small handmade clay frog. A species, so fraugs can differ, but the look is fixed: wide flat head, big round white eyes on top, long flat mouth, green clay. |
| **NFT** | One figure from the shared collection (Cardano policy `e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b`). Always referred to by asset fingerprint, never by a readable name. |
| **asset ID / fingerprint** | `asset1…` (CIP-14). Also accepted: the full unit hex (policy + name) or just the asset name hex. Gallery files are named by fingerprint. |
| **SKIN** | A fraug that absorbed one NFT's costume, colors, props and backdrop. Also the page tab where you make them. |
| **Fraugify** | The button that calls the image model (costs money). |
| **try** | One generated image. SKINs make one try per press. |
| **run** | One press of Fraugify (or Redo): the tries it made, its note and its prompt. |
| **Redo** | A new run for the same NFT, optionally steered by a reason chip or a note. |
| **reason chip** | Ears · Nose/muzzle · Teeth/whiskers · Eyes/lenses · Glow/background · Not frog enough · Other. Ticking one adds a fix to the redo and is recorded for `make rules`. |
| **More frog** | The most common note: push the frog head back over the costume. Built into the prompt now. |
| **Approve** (♥) | Choose a try as the SKIN for that NFT. It locks: no more edits until **Unlock to edit**. |
| **Set aside** | Park a SKIN that needs thought. **Rerun all set aside** redoes them all. |
| **Start over** | Archive every run and make a fresh one (old runs are kept). |
| **REVIEW** | The tab for judging SKINs: Grid or Rows view, To review / Approved / Set aside. |
| **gallery** | `gallery/<fingerprint>.webp` in the project repo: the shared archive. |
| **playbook** | `playbook/skins.md`: what the history of approvals and rejects taught, turned into rules. |
| **trouble traits** | NFT traits that most often needed redos (Snorkel, Angry Eyes, Grey Body, …). Each has its own rule. |
| **house style** | The rules every SKIN must meet: `rules.md`. |
| **Meme** | The other mode: drop in a meme and get it back with fraugs in place of the people. |
| **my fraug** | One saved try chosen as *the* fraug that memes use. SKINs ignore it. |
| **cap** | Your own monthly spending limit, set by `make init CAP=…` and kept in `data/settings.json` on your machine. Spending stops there. |
| **init** | `make init`: the required setup step. Saves your cap locally and your fal key in `.env`. `make check-init` says whether it's done. |
| **refs/mine/** | Your own fraug pictures (1–4). When the folder has any, they replace the shared reference. Gitignored. |
| **upload** | **Upload any character picture** in the SKIN tab: any character becomes a fraug. Stays local. |
| **collection/mine/** | Where approved SKINs of other NFTs and uploads go. Never in the shared gallery. |
| **prescreen** | Claude's first look: `make prescreen` lists new SKINs, Claude judges each at full size and records pass or redo. The REVIEW tab shows it; a person still decides. |
| **backtest** | Claude judging SKINs a person already decided, without seeing the decision, to measure agreement (`--backtest`, `score --backtest`). |
| **agreement** | How often Claude's verdict matched the person's (`make prescreen-score`). Its misses show taste that isn't written down yet. |
