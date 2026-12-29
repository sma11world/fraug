---
name: {skill}
description: Turn any picture or NFT into {a_name} ({description}), as a profile picture or as a meme with {names} in place of its people. Use when someone wants {a_name} pfp, avatar or SKIN, uploads a picture or a meme to turn into {names}, gives a Cardano NFT ({nft_id}), or asks for another try. Also use to set up the fraug tool, {ask_about} or explain its words.
---

# Make {a_name}

{name} is {description}. This skill makes two things with it:

- **a profile picture (a SKIN):** {a_name} wearing what a figure wears, from any Cardano NFT or
  any picture;
- **a meme:** the person's picture with every person in it replaced by {a_name}.

## Always

- **Ask before every paid call.** Say what you'll make, how many pictures and what they cost, then
  wait for a yes. A yes covers only what you described. Take prices from `init`, never from memory.
- **Never approve, save a rule or spend on your own.** Those are the person's clicks and answers.
- **Never handle the fal key.** Don't ask for it in chat, don't read or print `.env`, and don't put
  a key in a command. The person types it into their own terminal.
- **Name NFTs only by fingerprint** (`asset1…`). Never write an NFT's readable name or its
  collection's name in chat, file names, commits or pull requests.

## 1. Connect

If you have the fraug chat tools (`init`, `make_skin`, `regen_skin`, `fraugify_meme`, `spend`),
call `init` first, once per session. It's free, and the other tools refuse until it has run. If it
says setup is missing, go through `references/setup.md` with the person.

If you don't have them, the tool isn't connected. It runs on the person's own computer with their
own key, so it needs Claude Code or Claude Desktop. In a browser or on a phone, say so and stop:
don't draw {a_name} some other way. On their computer, offer to connect it, or to use its page
instead: both are in `references/setup.md`.

## 2. Make it

| They want | Call | Pictures paid for |
|---|---|---|
<!-- if collection -->
| {A_name} from an NFT | `make_skin(asset="asset1…")` | 1, or none if it's already approved or in the shared gallery |
<!-- end -->
<!-- if no_collection -->
| {A_name} from an NFT | `make_skin(asset="<unit hex>")` | 1, or none if it's already approved |
<!-- end -->
| {A_name} from a picture | `make_skin(image_path="/full/path.png")` | 1 |
| Another try, or a change | `regen_skin(…, note="…")` with the same asset or picture | 1 |
| A meme | `fraugify_meme(image_path="/full/path.png")` | a few: `init` says how many |
| A meme with one NFT's {name} | the same, with `asset="{asset}"` | a few |
| What's spent and left | `spend()` | none |

- The tools read pictures from the computer. If one was only pasted in the chat, ask for its path.
- If it's unclear whether they want a profile picture or a meme, ask. One character alone is
  usually a profile picture; people in a scene are a meme.
- If `make_skin` returns a SKIN free, show it. Make another only if they want one: that's
  `regen_skin`, and it's paid.
- Afterwards show every try with its file path, look at each yourself, and say plainly what is
  off (`references/rules.md`). Then offer one redo with a short, concrete note.
<!-- if note -->
  For example: "{note}".
<!-- end -->
- A meme has no redo of one picture: calling `fraugify_meme` again pays for all its tries again.

## 3. Keep it

- **A meme** is finished: its files are at the paths you showed. Copy the one they like wherever
  they want it.
- **A profile picture** is kept once the person approves it. Ask them to run
  `.venv/bin/fraug run` in the tool's folder (`init` says where it is), open http://127.0.0.1:8765,
  go to **REVIEW** and press **♥ Approve**. It's then locked: `regen_skin` refuses until they press **Unlock to edit**.
<!-- if collection -->
- SKINs of {name}'s own collections can be shared (`references/contributing.md`). Everything else
  stays on their computer.
<!-- end -->
<!-- if no_collection -->
- Every picture stays on their computer: {name} has no shared gallery.
<!-- end -->

## If it says no

- **The run would pass the monthly cap**: the cap did its job. Tell them what's left. Only they can
  raise it, with `.venv/bin/fraug init --cap <amount>`.
- **The image model failed**: say what it said. Don't retry without asking.
- Anything else: the table in `references/setup.md`.

## When they ask for more

| They want to | Open |
|---|---|
| Set up, connect a chat app, use their own pictures of {name}, fix a problem | `references/setup.md` |
| Have SKINs looked at, or judge one | `references/reviewing.md` and `references/rules.md` |
<!-- if collection -->
| Share SKINs, teach a trait, propose a rule, add a collection | `references/contributing.md` |
<!-- end -->
<!-- if no_collection -->
| Change a rule, add an NFT collection | `references/contributing.md` |
<!-- end -->
| Know what a word means | `references/lingo.md` |
<!-- if history -->
| Know why the rules are what they are | `references/history.md` |
<!-- end -->
