"""fraug for chat apps: an MCP server on stdio, so Claude Desktop, Claude Code or any MCP client
can make SKINs and memes of the character without the page.

    fraug mcp

It runs on your machine with your own fal key and monthly cap (`fraug init`): every picture is
paid by whoever runs it, never by anyone else. Same library, rules and ledger as the page. Every
word about the character comes from character/ (name, description, plain, note_example, home).

Tools (call init first: the others refuse until it has run in this session):
    init()                              setup steps, what each tool does and costs, how to keep
                                        a try, and what this tool is
    make_skin(asset? | image_path?, note?)
                                        a SKIN of any Cardano NFT (asset1…, unit hex or name hex)
                                        or of a picture file; an approved or shared SKIN
                                        comes back free
    regen_skin(asset? | image_path?, note?)
                                        a fresh try for that NFT or picture
    fraugify_meme(image_path, asset?, note?)
                                        every person in the meme becomes the character: the
                                        asset's SKIN (yours or the shared one), else its
                                        plain look
    spend()                             this month's spend, cap and what is left

Plain JSON-RPC over newline-delimited stdio (the MCP stdio transport), standard library only.
"""

import base64
import io
import json
import sys
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from fraug.character import Character, load_default
from fraug.engine import KEYS_URL, setup_status
from fraug.surfaces.studio import (
    CapReached,
    ChainUnreachable,
    Locked,
    ModelFailed,
    NotConfigured,
    NotFound,
    Studio,
)

ROOT = Path(__file__).resolve().parents[3]
PROTOCOL = "2025-06-18"
PREVIEW_PX = 768
MAX_UPLOAD = 20 * 1024 * 1024
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

# Every problem Studio reports, shown to the user in its own words.
STUDIO_ERRORS = (
    NotFound,
    ValueError,
    Locked,
    CapReached,
    ModelFailed,
    ChainUnreachable,
    NotConfigured,
)


# --- the words, all from the character -----------------------------------------------------
def such_as(character: Character, prefix: str) -> str:
    """prefix + character.toml's note_example in quotes, or nothing if it has none."""
    example = character.note_example
    return f"{prefix}'{example}'" if example else ""


def about(character: Character) -> str:
    """One line on what this tool makes."""
    return f"fraug turns NFTs and memes into {character.plural}: {character.description}."


def instructions(character: Character) -> str:
    one, many = character.one, character.plural
    return (
        f"{about(character)} Call init first and show the user what it says: the other tools "
        f"refuse until it has run. make_skin makes {one} profile picture (SKIN) from any "
        "Cardano NFT or a picture file; regen_skin makes a new try with a note"
        f"{such_as(character, ' such as ')}; fraugify_meme puts {many} in place of a meme's "
        "people. Every image is paid from the user's own fal account under their monthly cap: "
        "say what a call costs before making several, and check spend() when unsure."
    )


def note_schema(character: Character) -> dict:
    return {
        "type": "string",
        "description": "Optional direction" + such_as(character, ", e.g. "),
    }


def ids(character: Character) -> str:
    """What names an NFT. A fingerprint or a name is looked up in a collection's list."""
    if character.collections:
        return (
            "asset1… fingerprint (for another policy: <policy ID> asset1…), unit hex or asset "
            "name hex"
        )
    return "its full unit hex (policy + asset name)"


_PICTURE = {
    "type": "string",
    "description": "Path of a picture file (PNG, JPEG, WebP or GIF), instead of an NFT",
}


def tool_list(character: Character) -> list[dict]:
    one, plain, note = character.one, character.plain, note_schema(character)
    asset = {"type": "string", "description": f"Any Cardano NFT: {ids(character)}"}
    shared, yours = (
        ("approved or shared SKIN", " (yours or in the shared gallery)")
        if character.collections
        else ("approved SKIN", "")
    )
    skin_input = {
        "type": "object",
        "properties": {"asset": asset, "image_path": _PICTURE, "note": note},
    }
    return [
        {
            "name": "init",
            "description": "Start here, before any other tool. Free. Checks the fal setup and "
            "walks the user through it if it's missing, explains the tools and their cost, how "
            "to keep a new picture, and what this open-source tool covers.",
            "inputSchema": {"type": "object", "properties": {}},
        },
        {
            "name": "make_skin",
            "description": f"Make {one} SKIN (profile picture) of any Cardano NFT, or of a "
            "picture file: give asset or image_path, not both. Costs one image unless it "
            f"already has an {shared}, which is returned free.",
            "inputSchema": skin_input,
        },
        {
            "name": "regen_skin",
            "description": "Make a fresh SKIN try for an NFT or picture file (one image), "
            "optionally with a note.",
            "inputSchema": skin_input,
        },
        {
            "name": "fraugify_meme",
            "description": f"Replace every person in a meme picture with {one}. With an "
            f"asset that has a SKIN{yours}, they all become that SKIN; "
            f"otherwise the {plain}. "
            "Makes the configured number of tries (usually 3 images).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "image_path": {"type": "string", "description": "Path of the meme image file"},
                    "asset": {**asset, "description": "Optional NFT whose SKIN to use"},
                    "note": note,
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


SETUP_STEPS = f"""Setup (once, about five minutes):
1. Make a fal account at https://fal.ai and add some credit: every picture is paid from it.
2. Create an API key at {KEYS_URL}.
3. In a terminal, in the fraug folder: `make setup`, then `fraug init --cap 20` (your monthly
   spending cap in USD; the tool stops there). It asks for the key with hidden input and stores
   it in `.env`, readable only by you. Never paste the key into this chat.
4. `fraug check-init` should say Ready. Then call init again (or restart the chat app)."""


def active_policy(root: Path) -> str:
    """The policy of the collection being worked on; "" if the character has none."""
    from fraug.sources.registry import NoCollection, active

    try:
        return active(root).policy
    except NoCollection:
        return ""


def short(policy: str) -> str:
    return f"{policy[:6]}…{policy[-4:]}"


def about_tool(character: Character, policy: str) -> str:
    where = f" ({character.home})" if character.home else ""
    if policy:
        collection = f"""\
Its collection now: Cardano policy {short(policy)}. SKINs of that collection can be shared in
  the public gallery. Any other Cardano NFT, or a picture file, gets a SKIN too: those stay on
  your machine. Add a collection with `fraug add-collection` in a terminal, switch with
  `fraug use-collection <slug>`."""
    else:
        collection = """\
Any Cardano NFT, by its full unit hex, or any picture file gets a SKIN. They stay on your
  machine: this character has no NFT collection, so there is no shared gallery. The project's
  owner can add one with `fraug add-collection` in a terminal."""
    return f"""About this tool:
- fraug is open source{where}.
  It runs on your machine with your own fal key and cap: nobody else pays for your pictures
  and you pay for no one else's.
- Its folder here is {ROOT}. Run the `fraug` commands there, as `.venv/bin/fraug …`.
- {collection}"""


def guide(character: Character, price: float, tries: int) -> str:
    one, plain = character.one, character.plain
    share = (
        "To share it in the public gallery, commit its collection's folder in\n"
        f"`character/collections/` and open a pull request on {character.home}\n"
        "(`fraug check-gallery` first: CI runs the same check)."
        if character.home and character.collections
        else ""
    )
    if character.collections:
        which = "its asset1… fingerprint, unit hex or name hex, or of a picture file"
        free = "you approved one or the shared gallery has one"
        theirs = " (yours or the shared one)"
        kept = (
            " (and, for the collection, in\n"
            "its shared gallery), and locks it so make_skin returns it free."
        )
    else:
        which, free, theirs = f"{ids(character)}, or of a picture file", "you approved one", ""
        kept = ", and locks it so\nmake_skin returns it free."
    return f"""Tools (each picture costs ${price:.2f} from your fal account):
- make_skin(asset or image_path, note?): {one} SKIN (profile picture) of any Cardano NFT, from
  {which}. 1 picture; free if
  {free}.
- regen_skin(asset or image_path, note?): a fresh try, steered by a
  note{such_as(character, " such as ")}. 1 picture.
- fraugify_meme(image_path, asset?, note?): every person in a meme becomes {one}: the asset's
  SKIN{theirs}, else the {plain}. {tries} pictures (${price * tries:.2f}).
- spend(): this month's spend, your cap and what is left. Free. Your fal credit and keys are at
  {KEYS_URL}; your cap is in `data/settings.json`
  (change it with `fraug init --cap …`).

Keeping a picture: every try is saved in `library/`, but nothing is kept as the SKIN until you
approve it. Run `fraug run`, open http://127.0.0.1:8765, go to the REVIEW tab and press
♥ Approve on the try you like. That saves the SKIN as a PNG{kept}
{share}""".rstrip()


class ToolError(Exception):
    """A problem to show the user (bad input, cap reached, model failure)."""


class Tools:
    def __init__(
        self,
        studio: Studio | None,
        *,
        status: Callable[[], tuple[bool, str]] = lambda: (True, "Ready."),
        make_studio: Callable[[], Studio] | None = None,
        character: Character | None = None,
        policy: str | None = None,
    ):
        self._studio, self._status, self._make_studio = studio, status, make_studio
        self.character = character or (studio.character if studio else load_default())
        if policy is None:
            if studio and studio.collection:
                policy = studio.collection.policy
            else:  # before setup: the active collection, as `fraug collections` shows it
                policy = active_policy(ROOT)
        self.policy = policy
        self.started = False

    @property
    def studio(self) -> Studio:
        """The studio, once init has run and the fal setup is complete."""
        if not self.started:
            raise ToolError("Call init first: it checks your fal setup and explains the tools.")
        if self._studio is None:
            ok, message = self._status()
            if not ok or self._make_studio is None:
                raise ToolError(f"Setup isn't finished: {message} Call init for the steps.")
            self._studio = self._make_studio()
        return self._studio

    def init(self) -> tuple[str, list[Path]]:
        self.started = True
        ok, message = (True, "Ready.") if self._studio is not None else self._status()
        if not ok:
            return (
                f"Welcome to fraug. Setup isn't finished yet: {message}\n\n{SETUP_STEPS}\n\n"
                f"{about_tool(self.character, self.policy)}",
                [],
            )
        config = self.studio.config
        return (
            f"Welcome to fraug. {about(self.character)}\n"
            f"Setup: {message}\n\n"
            f"{guide(self.character, config.price_per_image_usd, config.tries_per_run)}"
            f"\n\n{about_tool(self.character, self.policy)}",
            [],
        )

    # --- helpers -------------------------------------------------------------------------
    def _call(self, action: Callable, *args, **kwargs):
        try:
            return action(*args, **kwargs)
        except STUDIO_ERRORS as error:
            raise ToolError(str(error.args[0] if error.args else error)) from error

    def _picture(self, image_path: str) -> Path:
        path = Path(image_path).expanduser()
        if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
            raise ToolError("image_path must be an existing PNG, JPEG, WebP or GIF file.")
        if path.stat().st_size > MAX_UPLOAD:
            raise ToolError("That image is over 20 MB.")
        return path

    def _item(self, asset: str) -> str:
        return self._call(self.studio.add_nft, asset.strip())

    def _skin_item(self, asset: str, image_path: str) -> tuple[str, str]:
        """(item, what to call it) for exactly one of an NFT or a picture file."""
        if bool(asset.strip()) == bool(image_path.strip()):
            raise ToolError("Give asset (an NFT ID) or image_path (a picture file), not both.")
        if asset.strip():
            item = self._item(asset)
            return item, self.studio.library.meta(item).get("fingerprint") or "that NFT"
        path = self._picture(image_path)
        item = self._call(self.studio.add_upload, path.read_bytes(), path.name, reuse=True)
        return item, path.name

    # --- tools ---------------------------------------------------------------------------
    def make_skin(self, asset: str = "", image_path: str = "", note: str = ""):
        item, what = self._skin_item(asset, image_path)
        if self.studio.library.meta(item).get("approved"):
            return f"{what} already has an approved SKIN (free).", [self.studio.skin_image(item)]
        shared = self.studio.shared_skin(self.studio.library.meta(item))
        if shared:
            return (
                f"{what} already has a SKIN in the shared gallery (free, nothing was made). "
                "regen_skin makes another one, which is paid.",
                [shared],
            )
        result = self._call(self.studio.make, item, note=note, tries=1, look=None)
        return self._made(what, result), result.tries

    def regen_skin(self, asset: str = "", image_path: str = "", note: str = ""):
        item, what = self._skin_item(asset, image_path)
        if self.studio.library.meta(item).get("approved"):
            raise ToolError(
                f"{what} has an approved SKIN, which is locked. Unlock it on the page's REVIEW "
                "tab first."
            )
        result = self._call(self.studio.make, item, note=note, tries=1, look=None)
        return self._made(what, result), result.tries

    def fraugify_meme(self, image_path: str, asset: str = "", note: str = ""):
        path = self._picture(image_path)
        plain = f"the {self.character.plain}"
        look, who = None, plain
        if asset.strip():
            item = self._item(asset)
            look, meta = self.studio.skin_image(item), self.studio.library.meta(item)
            fingerprint = meta.get("fingerprint")
            if look:
                shared = look == self.studio.shared_skin(meta)
                who = f"the {'shared ' if shared else ''}SKIN of {fingerprint}"
            else:
                who = f"{plain} ({fingerprint} has no generated SKIN yet)"
        meme = self._call(self.studio.add_meme, path.read_bytes(), path.name)
        result = self._call(self.studio.make, meme, note=note, look=look)
        return (
            f"Made with {who}: {len(result.tries)} tries, ${result.cost_usd:.2f}. "
            f"Saved in {self.studio.library.run_dir(meme, result.run)}.",
            result.tries,
        )

    def spend(self) -> tuple[str, list[Path]]:
        s = self.studio.spend()
        text = f"{s.month}: ${s.spent_usd:.2f} spent of ${s.cap_usd:.2f}, ${s.left_usd:.2f} left."
        return text, []

    def _made(self, what: str, result) -> str:
        return (
            f"New SKIN try for {what} (run {result.run}, ${result.cost_usd:.2f}). Approve it on "
            "the page's REVIEW tab to keep it."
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
                "instructions": instructions(tools.character),
            }
        )
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": tool_list(tools.character)})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        known = {t["name"] for t in tool_list(tools.character)}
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
    protocol_out = sys.stdout
    sys.stdout = sys.stderr  # stray prints from libraries must not corrupt the protocol stream
    # Starts even before `fraug init`, so init can walk the user through the setup.
    tools = Tools(
        None,
        status=lambda: setup_status(ROOT),
        make_studio=lambda: Studio.load(ROOT),
        policy=active_policy(ROOT),
    )
    serve(tools, sys.stdin, protocol_out)


if __name__ == "__main__":
    main()
