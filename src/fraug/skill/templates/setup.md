# Setup

The tool runs on the person's computer (macOS or Linux, Python 3.11) with their own fal.ai key and
their own monthly cap. Run `.venv/bin/fraug` commands in the tool's folder.

## 1. Find the tool

The right folder has `src/fraug/` and a `character/character.toml` that says `name = "{name}"`.
Look in the current folder, then next to this skill, then in the person's usual code folders. If
it's nowhere, **ask** where it is or whether to get it. After a yes:

<!-- if home -->
```sh
git clone {home}.git
```

<!-- end -->
<!-- if unshared -->
The person gives you the address to get it from.

<!-- end -->
Then, in the new folder:

```sh
make setup
```

## 2. Their cap and key

1. Ask for their **monthly cap** in dollars. The tool refuses any run that would pass it. If
   they're unsure, suggest starting small, $10 to $20.
2. They make an account and a key at https://fal.ai/dashboard/keys and add some credit.
3. **They run this in their own terminal, not you.** It asks for the key with hidden input:

   ```sh
   .venv/bin/fraug init --cap 20
   ```

4. `.venv/bin/fraug check-init` says Ready, or what is missing.

The cap is in `data/settings.json` and the key in `.env`. Git ignores both.

**To change them later:** the same command changes the cap and keeps the key. To replace the key,
the person opens `.env` in an editor, changes the `FAL_KEY` line, and restarts the page or chat app.

## 3. Connect the chat tools

Ask before changing a chat app's settings. Use the tool folder's full path.

Claude Code:

```sh
claude mcp add fraug -- /path/to/tool/.venv/bin/fraug mcp
```

Claude Desktop: Settings → Developer → Edit Config, add this, then restart it:

```json
{{"mcpServers": {{"fraug": {{"command": "/path/to/tool/.venv/bin/fraug", "args": ["mcp"]}}}}}}
```

Start a new chat and call `init`.

**Without chat tools**, the page does everything: `.venv/bin/fraug run`, then
http://127.0.0.1:8765. It only answers on that computer, and nothing is paid until the person
presses a button that makes pictures.

## Their own pictures of {name}

1 to 4 PNG, JPEG or WebP files in `character/refs/mine/` (git ignores it) replace the shared
reference for every SKIN and meme. Look at each first: it must clearly be {a_name}, because the
model is told that it is one. Restart the page or the chat app afterwards.

## Problems

| What you see | What to do |
|---|---|
| `check-init` isn't Ready | Step 2. A new clone needs it too. |
| "Call init first" | Call `init`: every new chat starts with it. |
| "This run would cost …" | Wait for next month, or the person raises the cap (step 2). |
| "Couldn't reach the blockchain or IPFS" | Public servers limit requests. Wait a minute and try again. |
<!-- if collection -->
| "That fingerprint isn't in" | For an NFT of another policy, put its policy ID before the fingerprint (`<policy ID> asset1…`), or use its full unit hex (policy + name). |
<!-- end -->
<!-- if no_collection -->
| "This character has no NFT collection yet" | A fingerprint can't be looked up. Use the NFT's full unit hex (policy + name), or save its picture and use that. |
<!-- end -->
| "has no image metadata on-chain" | Save the NFT's picture and use that instead. |
| "has an approved SKIN, which is locked" | The person presses **Unlock to edit** on the page. |
| `character/` can't be used | `.venv/bin/fraug check-character` names each problem. |
| "Requests must come from the fraug page" | Use http://127.0.0.1:8765 itself. Other sites can't spend through it. |
