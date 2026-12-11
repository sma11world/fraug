"""fraug for chat apps: an MCP server on stdio, so Claude Desktop, Claude Code or any MCP client
can make SKINs and fraugify memes without the page.

    make mcp            (or: .venv/bin/python -m fraug.mcp_server)

It works on the active collection (fraug.registry). It runs on your machine with your own fal
key and monthly cap (`make init`): every picture is paid by whoever runs it, never by anyone
else. Same library, rules and ledger as the page.

Tools (call init first: the others refuse until it has run in this session):
    init()                           setup steps for fal, what each tool does and costs, how to keep
                                     a try, and what this tool is (open source, one collection)
    make_skin(asset, note?)          a SKIN for an NFT (asset1…, unit hex or name hex); an approved
                                     SKIN is returned as it is
    regen_skin(asset, note?)         a fresh try for that NFT, with an optional note
    fraugify_meme(image_path, asset?, note?)
                                     every person in the meme becomes a fraug: the asset's SKIN if
                                     one was generated, otherwise the plain green fraug
    spend()                          this month's spend, cap and what is left

Plain JSON-RPC over newline-delimited stdio (the MCP stdio transport), standard library only.
"""

import base64
import io
import json
import sys
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PIL import Image

from fraug.budget import read_spend
from fraug.generate import CapReached, Locked, run
from fraug.nft import POLICY_ID, parse_asset_id
from fraug.server import ROOT, App, HttpError
from fraug.settings import KEYS_URL

PROTOCOL = "2025-06-18"
PREVIEW_PX = 768
MAX_UPLOAD = 20 * 1024 * 1024
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

INSTRUCTIONS = (
    "fraug turns NFTs and memes into fraugs, a clay frog species. Call init first and show "
    "the user what it says: the other tools refuse until it has run. make_skin makes a fraug "
    "profile picture (SKIN) from a Cardano NFT; regen_skin makes a new try with a note such as "
    "'more frog'; fraugify_meme puts fraugs in place of a meme's people. Every image is paid "
    "from the user's own fal account under their monthly cap: say what a call costs before "
    "making several, and check spend() when unsure."
)

_ASSET = {"type": "string", "description": "asset1… fingerprint, unit hex or asset name hex"}
_NOTE = {"type": "string", "description": "Optional direction, e.g. 'more frog, no hood'"}
TOOLS = [
    {
        "name": "init",
        "description": "Start here, before any other tool. Free. Checks the fal setup and walks "
        "the user through it if it's missing, explains the tools and their cost, how to keep a "
        "new picture, and what this open-source tool covers.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "make_skin",
        "description": "Make a fraug SKIN (profile picture) for an NFT. Costs one image unless "
        "the NFT already has an approved SKIN, which is returned free.",
        "inputSchema": {
            "type": "object",
            "properties": {"asset": _ASSET, "note": _NOTE},
            "required": ["asset"],
        },
    },
    {
        "name": "regen_skin",
        "description": "Make a fresh SKIN try for an NFT (one image), optionally with a note.",
        "inputSchema": {
            "type": "object",
            "properties": {"asset": _ASSET, "note": _NOTE},
            "required": ["asset"],
        },
    },
    {
        "name": "fraugify_meme",
        "description": "Replace every person in a meme picture with a fraug. With an asset that "
        "has a generated SKIN, they all become that SKIN; otherwise the plain green fraug. "
        "Makes the configured number of tries (usually 3 images).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_path": {"type": "string", "description": "Path of the meme image file"},
                "asset": {**_ASSET, "description": "Optional NFT whose SKIN to use"},
                "note": _NOTE,
            },
            "required": ["image_path"],
        },
    },
    {
        "name": "spend",
        "description": "This month's spend, the monthly cap and what is left. Free.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


class ToolError(Exception):
    """A problem to show the user (bad input, cap reached, model failure)."""


def short(policy: str) -> str:
    return f"{policy[:6]}…{policy[-4:]}"


REPO = "https://github.com/sma11world/fraug"

SETUP_STEPS = f"""Setup (once, about five minutes):
1. Make a fal account at https://fal.ai and add some credit: every picture is paid from it.
2. Create an API key at {KEYS_URL}.
3. In a terminal, in the fraug folder: `make setup`, then `make init CAP=20` (your monthly
   spending cap in USD; the tool stops there). It asks for the key with hidden input and stores
   it in `.env`, readable only by you. Never paste the key into this chat.
4. `make check-init` should say Ready. Then call init again (or restart the chat app)."""


def roadmap(policy: str) -> str:
    return f"""About this tool:
- fraug is open source ({REPO}). It runs on your machine with your own fal key and cap: nobody
  else pays for your pictures and you pay for no one else's.
- It works on one NFT collection at a time. Active now: Cardano policy {short(policy)}. Add
  another with `make add-collection` in a terminal (it asks only for the policy ID and checks it
  on-chain), switch with `make use-collection SLUG=…`, and share it by pull request. Single NFTs
  from other policies and plain uploads work on the page but aren't developed for chat yet.
- Next: with the proof of concept working, development moves to an animation pipeline."""


def guide(price: float, tries: int) -> str:
    return f"""Tools (each picture costs ${price:.2f} from your fal account):
- make_skin(asset, note?): a fraug SKIN (profile picture) for an NFT, from its asset1…
  fingerprint, unit hex or name hex. 1 picture; free if the NFT already has an approved SKIN.
- regen_skin(asset, note?): a fresh try, steered by a note such as "more frog, no hood".
  1 picture.
- fraugify_meme(image_path, asset?, note?): every person in a meme becomes a fraug: the asset's
  SKIN if one was made, else the plain green fraug. {tries} pictures (${price * tries:.2f}).
- spend(): this month's spend, your cap and what is left. Free. Your fal credit and keys are at
  {KEYS_URL}; your cap is in `data/settings.json` (change it with `make init CAP=…`).

Keeping a picture: every try is saved in `library/`, but nothing is kept as the NFT's SKIN until
you approve it. Run `make run`, open http://127.0.0.1:8765, go to the REVIEW tab and press
♥ Approve on the try you like. That writes `collection/skins/<fingerprint>.png` and
`gallery/<fingerprint>.webp`, and locks the SKIN so make_skin returns it free. To share it in the
public gallery, commit `gallery/` and `picks/approved.json` and open a pull request on {REPO}
(`make check-gallery` first: CI runs the same check)."""


class Tools:
    def __init__(
        self,
        app: App | None,
        *,
        status: Callable[[], tuple[bool, str]] = lambda: (True, "Ready."),
        make_app: Callable[[], App] | None = None,
        policy: str | None = None,
    ):
        self._app, self._status, self._make_app = app, status, make_app
        if policy is None:
            policy = app.collection.policy if app and app.collection else POLICY_ID
        self.policy = policy
        self.started = False

    @property
    def app(self) -> App:
        """The app, once init has run and the fal setup is complete."""
        if not self.started:
            raise ToolError("Call init first: it checks your fal setup and explains the tools.")
        if self._app is None:
            ok, message = self._status()
            if not ok or self._make_app is None:
                raise ToolError(f"Setup isn't finished: {message} Call init for the steps.")
            self._app = self._make_app()
        return self._app

    def init(self) -> tuple[str, list[Path]]:
        self.started = True
        ok, message = (True, "Ready.") if self._app is not None else self._status()
        if not ok:
            return (
                f"Welcome to fraug. Setup isn't finished yet: {message}\n\n{SETUP_STEPS}\n\n"
                f"{roadmap(self.policy)}",
                [],
            )
        config = self.app.config
        return (
            f"Welcome to fraug: it turns NFTs and memes into fraugs, a clay frog species.\n"
            f"Setup: {message}\n\n{guide(config.price_per_image_usd, config.tries_per_run)}"
            f"\n\n{roadmap(self.policy)}",
            [],
        )

    # --- helpers -------------------------------------------------------------------------
    def _item(self, asset: str) -> str:
        app = self.app
        try:
            kind, _ = parse_asset_id(asset, self.policy)
        except ValueError as error:
            raise ToolError(str(error)) from error
        if kind == "unit":
            raise ToolError(
                f"fraug works on one collection at a time, and the active one is policy "
                f"{short(self.policy)}. Switch with `make use-collection SLUG=…` (or add that "
                "policy with `make add-collection`); single NFTs from other policies aren't "
                "developed for chat yet."
            )
        try:
            return app.add_nft(asset.strip(), pick_random=False)["id"]
        except HttpError as error:
            raise ToolError(str(error)) from error

    def _skin_image(self, item_id: str) -> Path | None:
        """The approved try, or else the newest generated one."""
        meta = self.app.library.meta(item_id)
        approved = self.app._approved_try(item_id, meta)
        if approved:
            return approved
        runs = self.app.library.runs(item_id)
        tries = self.app.library.tries(item_id, runs[-1]) if runs else []
        return tries[0] if tries else None

    def _run(self, item_id: str, note: str, *, tries: int | None = None, fraug: Path | None = None):
        config = self.app.config
        if tries is not None:
            config = replace(config, tries_per_run=tries)
        try:
            return run(
                self.app.library,
                item_id,
                note=note,
                config=config,
                ledger=self.app.ledger,
                call_model=self.app.call_model(),
                chosen_fraug=fraug,
            )
        except (Locked, CapReached, ValueError, KeyError) as error:
            raise ToolError(str(error.args[0] if error.args else error)) from error
        except Exception as error:  # noqa: BLE001 - the model's own words are the useful message
            raise ToolError(f"The image model failed: {type(error).__name__}: {error}") from error

    # --- tools ---------------------------------------------------------------------------
    def make_skin(self, asset: str, note: str = "") -> tuple[str, list[Path]]:
        item = self._item(asset)
        meta = self.app.library.meta(item)
        if meta.get("approved"):
            path = self._skin_image(item)
            return f"{meta.get('fingerprint')} already has an approved SKIN (free).", [path]
        result = self._run(item, note, tries=1)
        return self._made(meta, result), result.tries

    def regen_skin(self, asset: str, note: str = "") -> tuple[str, list[Path]]:
        item = self._item(asset)
        meta = self.app.library.meta(item)
        if meta.get("approved"):
            raise ToolError(
                f"{meta.get('fingerprint')} has an approved SKIN, which is locked. Unlock it on "
                "the page's REVIEW tab first."
            )
        result = self._run(item, note, tries=1)
        return self._made(meta, result), result.tries

    def fraugify_meme(
        self, image_path: str, asset: str = "", note: str = ""
    ) -> tuple[str, list[Path]]:
        path = Path(image_path).expanduser()
        if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
            raise ToolError("image_path must be an existing PNG, JPEG, WebP or GIF file.")
        if path.stat().st_size > MAX_UPLOAD:
            raise ToolError("That image is over 20 MB.")
        fraug, who = None, "the plain green fraug"
        if asset.strip():
            item = self._item(asset)
            fraug = self._skin_image(item)
            fingerprint = self.app.library.meta(item).get("fingerprint")
            if fraug:
                who = f"the SKIN of {fingerprint}"
            else:
                who = f"the plain green fraug ({fingerprint} has no generated SKIN yet)"
        try:
            meme = self.app.add_meme(path.read_bytes(), path.name)["id"]
        except HttpError as error:
            raise ToolError(str(error)) from error
        result = self._run(meme, note, fraug=fraug)
        return (
            f"Fraugified with {who}: {len(result.tries)} tries, ${result.cost_usd:.2f}. "
            f"Saved in {self.app.library.run_dir(meme, result.run)}.",
            result.tries,
        )

    def spend(self) -> tuple[str, list[Path]]:
        s = read_spend(self.app.ledger, cap_usd=self.app.config.monthly_cap_usd, now=datetime.now())
        text = f"{s.month}: ${s.spent_usd:.2f} spent of ${s.cap_usd:.2f}, ${s.left_usd:.2f} left."
        return text, []

    def _made(self, meta: dict, result) -> str:
        return (
            f"New SKIN try for {meta.get('fingerprint') or 'the upload'} (run {result.run}, "
            f"${result.cost_usd:.2f}). Approve it on the page's REVIEW tab to keep it."
        )


def _preview(path: Path) -> dict:
    with Image.open(path) as image:
        image = image.convert("RGB")
        image.thumbnail((PREVIEW_PX, PREVIEW_PX))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=88)
    return {
        "type": "image",
        "data": base64.b64encode(buffer.getvalue()).decode(),
        "mimeType": "image/jpeg",
    }


def handle(tools: Tools, message: dict) -> dict | None:
    """One JSON-RPC message in, its response out (None for notifications)."""
    method, params, msg_id = message.get("method"), message.get("params") or {}, message.get("id")
    if msg_id is None:  # a notification, e.g. notifications/initialized
        return None

    def reply(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    if method == "initialize":
        return reply(
            {
                "protocolVersion": params.get("protocolVersion") or PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "fraug", "version": "1.0"},
                "instructions": INSTRUCTIONS,
            }
        )
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": TOOLS})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        known = {t["name"] for t in TOOLS}
        if name not in known:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": -32602, "message": f"Unknown tool: {name}"},
            }
        try:
            clean = {k: str(v)[:2000] for k, v in args.items() if isinstance(v, (str, int))}
            text, images = getattr(tools, name)(**clean)
        except (ToolError, TypeError) as error:
            return reply({"content": [{"type": "text", "text": str(error)}], "isError": True})
        paths = "\n".join(str(p) for p in images)
        content = [{"type": "text", "text": text + (f"\nFiles:\n{paths}" if paths else "")}]
        content += [_preview(p) for p in images]
        return reply({"content": content, "isError": False})
    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve(tools: Tools, stdin=None, stdout=None) -> None:
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            response = handle(tools, message)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()


def main() -> None:
    from fraug.generate import Config
    from fraug.registry import active, make_active_collection
    from fraug.settings import load, status

    def make_app() -> App:
        return App(
            library_root=ROOT / "library",
            ledger=ROOT / "data" / "ledger.jsonl",
            config=Config.load(ROOT / "config.json", cap_usd=load(ROOT).monthly_cap_usd),
            collection=make_active_collection(ROOT),
        )

    protocol_out = sys.stdout
    sys.stdout = sys.stderr  # stray prints from libraries must not corrupt the protocol stream
    # Starts even before `make init`, so init can walk the user through the setup.
    tools = Tools(None, status=lambda: status(ROOT), make_app=make_app, policy=active(ROOT).policy)
    serve(tools, sys.stdin, protocol_out)


if __name__ == "__main__":
    main()
