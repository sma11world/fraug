# In a chat app

fraug also runs as an [MCP](https://modelcontextprotocol.io) server, so you can make SKINs and
memes by asking in Claude Desktop, Claude Code or any MCP client, without the page: "make a SKIN
for asset1…", "another one, brighter", "fraugify ~/Desktop/meme.png". It runs on your machine with
your own fal key and cap, exactly like the page.

Claude Code:

```sh
claude mcp add fraug -- /path/to/project/.venv/bin/fraug mcp
```

Claude Desktop (Settings → Developer → Edit Config, then restart it):

```json
{"mcpServers": {"fraug": {"command": "/path/to/project/.venv/bin/fraug", "args": ["mcp"]}}}
```

It starts even before `make init`: ask it to start and it calls `init`, which checks your fal setup
and walks you through it if anything is missing. The other tools refuse until `init` has run. Never
paste your fal key into the chat; `make init` asks for it with hidden input.

| Tool | Cost | What it does |
|---|---|---|
| `init()` | free | Call first: fal setup steps, the tools and their cost, how to keep a try |
| `make_skin(asset or image_path, note?)` | 1 picture, free if approved or shared | A SKIN of any Cardano NFT or of a picture file |
| `regen_skin(asset or image_path, note?)` | 1 picture | A fresh try, with an optional note |
| `fraugify_meme(image_path, asset?, note?)` | tries per run (3) | Every person becomes the asset's SKIN if there is one, else the plain character |
| `spend()` | free | This month's spend, cap and what's left |

An NFT is named by its full unit hex (policy + name). In the active
[collection](collections.md), its `asset1…` fingerprint or name hex works too. SKINs of other NFTs
and of pictures stay on your machine, never in a gallery. New tries land in `library/` like the
page's; approve keepers on the REVIEW tab.

Every word the tools say about the character comes from `character/`.
