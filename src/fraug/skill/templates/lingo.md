# Words

| Word | Means |
|---|---|
| **{name}** | The character: {description}. |
| **fraug** | The tool this skill uses. It runs on your computer, with a page and chat tools. |
| **SKIN** | {A_name} profile picture that took on one figure's costume, colors, props and backdrop. Also the page tab where you make them. |
<!-- if collection -->
| **fingerprint** | `asset1…`, how an NFT is always named here. The page and chat also accept the full unit hex (policy + name), or the name hex alone for the active collection. |
<!-- end -->
<!-- if no_collection -->
| **fingerprint** | `asset1…`, how an NFT is always named here. To give one, use its full unit hex (policy + name). |
<!-- end -->
| **upload** | Any picture you turn into {a_name}. It stays on your computer. |
| **Fraugify** | The button that makes pictures. It costs money. |
| **try** | One generated picture. |
| **run** | The tries made by one press or one chat call, with their note and prompt. |
| **Redo** | A new run for the same NFT or picture, with a reason or a note. |
| **reason** | Why a try was wrong: {chips}. It adds a fix to the redo and is kept as evidence. |
<!-- if quick -->
| **quick note** | A ready-made redo note on the page: {quick}. |
<!-- end -->
| **Approve** (♥) | A person chooses a try as the SKIN. It's locked until **Unlock to edit**. |
| **Set aside** | Parks a SKIN that needs thought. **Rerun all set aside** redoes them all (paid). |
| **Start over** | Archives every run and makes a fresh one (paid). Old runs are kept. |
| **REVIEW** | The page tab for judging SKINs: To review, Approved, Set aside. |
| **my {name}** | A try you chose as the look memes use. Without one it's the {plain}. |
<!-- if collection -->
| **collection** | NFTs under one Cardano policy that {name} has been taught. Others work too, but stay on your computer. |
| **gallery** | A collection's shared SKINs, one per NFT, in `character/collections/<slug>/gallery/`. |
| **trait rule** | What a trait must look like, sent with every NFT that has it. Taught at `/teach`. |
| **trait guide** | Approved SKINs that show a trait best, for people and Claude to judge by. |
<!-- end -->
<!-- if no_collection -->
| **collection** | NFTs under one Cardano policy, with their own rules and their own gallery. {name} has none yet. |
<!-- end -->
| **prescreen** | Claude's first look at new SKINs. A person still decides. |
| **backtest** | Claude judging SKINs a person already decided, without seeing the decision. |
| **ledger** | `data/ledger.jsonl`, the local list of every paid run. Your monthly cap is checked against it. |
