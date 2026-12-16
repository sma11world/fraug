# Spec: surfaces — V2

Status: accepted 2026-12-15 (implemented on `v2`, owner approved); approved 2026-12-15 (decisions below). Module 4 of 8 in `capability-map.md` (depends on
`engine`, implemented on branch `v2`).

## Objective

The capability map says surfaces are "thin adapters over the engine: CLI/Makefile, local page,
MCP server, batch. No character or chain logic of their own." Today they aren't:

- **`server.py` (826 lines) is the page and the business logic at once.** Its `App` class holds
  adding items, making runs, the chosen look, the review queue, bulk review, approve and unlock,
  picks, the gallery list, the trait guide, thumbnails and the fal balance. The HTTP handler
  (180 lines) sits in the same file.
- **The MCP server is built on the page.** `mcp_server.py` imports `App` and `HttpError` from
  `server.py`, turns HTTP errors back into chat errors, and calls a private method
  (`app._approved_try`).
- **Fraug is hardcoded in the surfaces.** The chat tools say "the plain green fraug" four times
  and carry this repo's GitHub URL and a product roadmap line. The page hardcodes the review
  chips ("Ears", "Nose/muzzle", … "Not frog enough") although their fix texts already live in
  `character/rules.toml`, the 4-line "More frog" redo note, "the original green fraug", the
  note placeholder "more frog, no rat teeth", and fraug's green as the page colour (`--frog`).
  A fork would have to edit Python and HTML to change any of it.
- **Chat does less than the engine.** The engine makes a SKIN from any Cardano NFT or an
  uploaded picture; the chat tools refuse both ("aren't developed for chat yet"). Goal 1 of V2
  is a chat skill that makes a pfp or a meme from what the user gives it.
- **Module paths are the user interface.** Chat apps are configured with
  `python -m fraug.mcp_server`, so every internal move breaks them.

After this module:

- **One shared service, `Studio`, does everything a user can ask for**: add an NFT, an upload or
  a meme; make, redo or refine; preview the prompt; choose the look memes use; spend. It knows
  no HTTP and no JSON-RPC. The page and the chat tools both call it, and they can't drift apart.
- **Each surface only translates.** The page turns requests into `Studio` calls and errors into
  HTTP statuses; the MCP server does the same with tool calls and chat errors; batch and
  bake-off are command lines. None reads the library, the engine or the chain itself.
- **Every word about the character comes from `character/`.** Review chips, quick notes, the
  note example, the page colour, the "plain" fallback ("the original fraug"), and where to
  share. A fork changes `character/` and the page and chat follow.
- **Chat can do what the page can.** `make_skin` takes any Cardano NFT ID or a picture file;
  other NFTs and uploads use the default collection's rules and stay local, as on the page.
- **One stable command.** `python -m fraug <command>` (also installed as `fraug <command>`)
  is the only entry point users and the Makefile name. Internal modules can move again without
  breaking anyone's chat app.

Who it serves: the owner on the page; anyone using fraug from Claude (chat); a fork, which
changes `character/` and gets a page and chat tools that speak for its character.

## What changes on disk

```
src/fraug/server.py, mcp_server.py, batch.py, bakeoff.py, static/   removed: moved into ↓
src/fraug/surfaces/
  __init__.py     what each surface is; the import rules below
  studio.py       Studio: every user action, shared by all surfaces (no HTTP, no JSON-RPC)
  desk.py         the review desk: queue, bulk review, approve, unlock, aside, restart, picks,
                  gallery list, trait guide (moved from App as is; see "The review desk")
  page.py         the local page: HTTP routes, security checks, static files, errors → statuses
  mcp.py          the chat tools: JSON-RPC on stdio, tool text, errors → chat errors
  batch.py        make batch (CLI)          ← batch.py
  bakeoff.py      make bakeoff (CLI)        ← bakeoff.py
  static/         index.html, traits.html   ← static/
src/fraug/__main__.py   python -m fraug <command>: run, mcp, batch, bakeoff, init, check-init, …
pyproject.toml          [project.scripts] fraug = "fraug.__main__:main"; package-data path
character/character.toml   gains accent, home, plain; quick notes (see Decisions)
character/rules.toml       [reasons] gain labels (see Decisions)
```

Files move with `git mv` so history follows them.

## Python interface

```python
# fraug.surfaces.studio
class NotFound(Exception): ...        # no such item / run / try
class ChainUnreachable(Exception): ...  # Koios or IPFS didn't answer (the page shows 502)
class ModelFailed(Exception): ...     # the image model failed; its own words are the message
# plus, unchanged: ValueError (bad input, plain words), engine.Locked, engine.CapReached

class Studio:
    def __init__(self, engine: Engine, *, collection: Collection | None, data_dir: Path): ...
    @classmethod
    def load(cls, root: Path) -> "Studio": ...   # Engine.load + the active collection

    character: Character                          # what surfaces read their words from

    # adding (free)
    def add_nft(self, text: str | None = None, *, random: bool = False) -> str: ...
    def add_upload(self, data: bytes, filename: str) -> str: ...
    def add_meme(self, data: bytes, filename: str) -> str: ...

    # making (paid; every one is one Engine.run)
    def make(self, item: str, *, note: str = "", refine: tuple[int, int] | None = None,
             prompt: str | None = None, tries: int | None = None) -> RunResult: ...
        # SKINs make one try, memes the configured tries, as now; memes use the chosen look
    def prompt(self, item: str) -> dict: ...      # {"current": preview prompt, "last": sent}

    # the look every person in a meme becomes
    def look(self) -> Path | None: ...
    def choose_look(self, url: str | None, *, reset: bool = False) -> dict: ...

    def skin_image(self, item: str) -> Path | None: ...  # approved try, else newest
    def spend(self) -> Spend: ...
```

The page's `App` and the MCP `Tools` keep their names and constructor arguments for the tests
(as `App` did in the engine module), so their existing tests prove nothing changed.

## The review desk

Reviewing, approving and publishing belong to the next modules, `teach` and `gallery`. Moving
that logic into its final shape now would mean designing those modules here. So `desk.py`
takes the review methods out of `App` unchanged, behind one class (`Desk(studio, ...)`), and
the page calls it like any other service. `teach` and `gallery` then take their parts out of
`desk.py`; when both are done it should be gone or tiny. This spec changes no review behavior.

## Character words come from `character/`

| On screen today (hardcoded) | From after this module |
|---|---|
| Review chips "Ears", "Nose/muzzle", … "Not frog enough", "Other" | `rules.toml` `[reasons]`, each with a `label` (its fix text is already there) |
| "More frog" chip and its 4-line note | `character.toml` `[[quick_notes]]` (`label`, `text`), text moved verbatim |
| Note placeholder "e.g. more frog, no rat teeth" | `note_example` (already in `character.toml`) |
| "the original green fraug" (page), "the plain green fraug" (chat ×4) | `plain` (new, e.g. "the original green fraug") |
| Page colour `--frog: #3f8f3a` | `accent` (new, optional; default a neutral colour); CSS var `--accent` |
| GitHub URL in chat text | `home` (new, optional: where to share; chat leaves the line out without it) |

The page gets these through `/api/state` (`character`: name, description, note example,
plain, accent, reasons with labels, quick notes). The `no character in code` test is extended
to `surfaces/static/*.html` (no "frog", no "clay").

## Behavior that must not change

| What | Pinned by |
|---|---|
| Every page request and answer, status codes and error texts | `test_server`, `test_page` (moved, names kept) |
| Security: `X-Fraug` header on every POST, host must be 127.0.0.1/localhost, upload limits | `test_server` |
| Every chat tool's arguments, answers and errors for what it does today | `test_mcp_server` |
| Spending: every paid picture is one `Engine.run`; costs shown before paying | `test_boundaries` |
| Prompts, byte for byte | goldens |
| `make` target names and what they do | a test that every Makefile module path imports |

Changed on purpose (Decisions): chat `make_skin` accepts other NFTs and picture files; the
"plain" wording; the page colour comes from the character.

## Tech Stack

Python 3.11 standard library (http.server, json), Pillow, pytest, ruff. The page stays one
static HTML file with plain JavaScript. No new dependency.

## Commands

```sh
make run / make mcp / make batch N=… / make bakeoff     # unchanged names
python -m fraug run | mcp | batch | bakeoff | init | check-init | …   # what make runs
fraug mcp                                               # what a chat app is configured with
make lint test
```

README's chat setup becomes `claude mcp add fraug -- /path/to/fraug/.venv/bin/fraug mcp`.
Anyone already set up must change that one line (the release notes and `init` say so).

## Code Style

As before. A surface after this module, for example a page route:

```python
if path == "/api/nfts":
    data = self._json_body(body)
    self._json({"id": studio.add_nft(str(data.get("id", ""))[:200], random=bool(data.get("random")))})
```

and errors are mapped in one place per surface (`page.STATUS = {NotFound: 404, ValueError: 400,
Locked: 409, CapReached: 402, ModelFailed: 502, ChainUnreachable: 502}`).

## Testing Strategy

- Existing page, MCP, batch and page-HTML tests keep their names and pass (name diff against
  the start of this module).
- New `test_studio.py`: every action through `Studio` with a fake model and fake chain,
  including the errors each raises.
- `test_boundaries.py` grows: `page.py` and `mcp.py` import no `fraug.engine`, `fraug.sources`
  or library code, only `surfaces.studio`/`surfaces.desk`; `mcp.py` never imports `page.py`;
  no surface reads `library/` paths itself.
- The robot fixture: `/api/state` and the chat `init` text speak of robo, with robo's chips and
  accent, and never mention fraug's green or frogs.
- `test_no_character_in_code` covers the static HTML.
- `python -m fraug --help` lists the commands; each Makefile target's module path imports.

## Boundaries

- **Always:** keep every request, answer and error the same unless Decisions says otherwise;
  keep the security checks; one commit per task.
- **Ask first:** any change to what a paid action costs or when it is paid; any new endpoint
  or chat tool; any page redesign beyond the colour and the words.
- **Never:** a surface calling the model or the ledger itself; character words in surface code;
  a paid call in a test.

## Success Criteria

- [x] `src/fraug/surfaces/` exists as above; `server.py`, `mcp_server.py`, `batch.py`,
      `bakeoff.py` and `static/` are gone from `src/fraug/`.
- [x] Page and chat call only `Studio`/`Desk`; the MCP server doesn't import the page.
- [x] `page.py` is only routing, checks and status mapping (no library, engine or chain calls).
- [x] No fraug words or colour in surface code or HTML; with the robot character the page and
      chat speak of robo.
- [x] Chat `make_skin` works for an NFT of another policy and for a picture file (fake model).
- [x] `python -m fraug <command>` and the `fraug` script run every surface; the Makefile uses
      them; README's chat setup uses `fraug mcp`.
- [x] All existing tests pass with their names; goldens byte-identical; lint clean.
- [x] Real run: the page loads, looks and reads as before (fraug's green, same chips and
      words), the prompt views equal the baseline, spend $0.00; `fraug mcp` answers `init`
      in a real MCP handshake. No paid click.

## Out of Scope (Deferred)

- **Redesigning review, approve and publish:** that's `teach` and `gallery`. `desk.py` holds it
  unchanged until then.
- **The skill text in `fraug-skin`:** that's `skill`. This module gives it a stable command
  (`fraug mcp`) and fuller tools to describe.
- **A page redesign, a JS framework or a build step:** the page stays one static file.
- **Hosting the page or chat tools for other people:** local only (capability map decision 1).
- **New chat tools** (spend history, review from chat): not asked for yet.

## Decisions (owner, 2026-12-15: all recommendations taken)

1. **`[reasons]` become small tables** (`ears = { label = "Ears", fix = "…" }`): a `pack-format`
   change to the loader, the checker, fraug's file and the robot fixture. No old form kept.
2. **The "More frog" chip's text moves verbatim** to `character.toml` `[[quick_notes]]`; nothing
   sent changes.
3. **Chat `make_skin` accepts any Cardano NFT ID and an optional `image_path`** (local only,
   never in the gallery, 1 picture). Tool names stay.
4. **The roadmap line is dropped from chat;** the GitHub URL becomes `home` in `character.toml`.
5. **`python -m fraug <command>` and the `fraug` script** are the one entry point; existing chat
   setups change one line once.
