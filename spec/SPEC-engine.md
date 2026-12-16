# Spec: engine — V2

Status: implemented on branch `v2` (Tasks 1–6), accepted 2026-12-15. Approved 2026-12-15 (decisions below). Module 3 of 8 in `capability-map.md` (depends on
`pack-format` and `sources`, both implemented on branch `v2`).

## Objective

One pipeline that makes a picture for any character: **a subject and a mode go in, a saved run
comes out**, with the cap checked before and the cost logged after. Today that pipeline is
`generate.run()`. It has ten keyword arguments, and it finds the character through a hidden global
(`load_default()`, called six times inside `generate.py`). It decides the prompt from the
library item's kind in an `if/elif` chain, and it has a second paid path (`paid_images`) that
nothing calls any more. The model code (`fal_model.py`) imports its own types from `generate`,
so the provider depends on the core instead of the other way round. Budget, settings, library
and prompts are loose top-level modules, and every surface (page, MCP, batch, bake-off) wires
them together itself.

After this module:

- **One object runs everything.** An `Engine` is built once per process from a character, the
  model config, a library, the ledger and an image model. Surfaces call three things:
  `add` (a subject or a meme becomes a library item), `preview` (the exact prompt and images a
  run would send, free) and `run` (pay, save, log). Nothing in the engine reads a global
  character.
- **Two modes, every character.** `pfp`: the character absorbs a figure (fraug's SKIN). `meme`:
  the people in a meme become the character. Meme mode needs nothing from a pack beyond its name
  and description (decision 4 in the capability map), so any valid `character/` can make both.
- **Preview is what run sends.** `run` = `preview` + pay + save. The page's "prompt for the next
  redo" view, the MCP tools and batch all read the same `preview`, so a shown prompt can't drift
  from the sent one.
- **The provider sits behind a small interface.** `ImageModel` is one callable type in the engine;
  fal is its only implementation and imports from the engine, never the reverse. Tests pass a
  fake.
- **Spending behavior is unchanged.** Same cap check, same in-flight reservation shared by every
  run in the process, same ledger line, same "paid as soon as images come back, even if saving
  fails". Same settings file and `make init` gate. (The owner's rule: spending rules are local
  and don't change.)

Who it serves: every surface (`surfaces` module, next), and a fork, whose `character/` runs
through the same engine without touching it.

## Python interface

```python
# fraug.engine (the package: the only import surfaces need)

Mode = Literal["pfp", "meme"]

class Locked(Exception): ...      # the item is approved; nothing may regenerate it
class CapReached(Exception): ...  # the run would take this month's spend past the cap

@dataclass(frozen=True)
class Job:
    item: str                                 # a library item id
    note: str = ""                            # the user's extra direction
    tries: int | None = None                  # None: config.tries_per_run
    look: Path | None = None                  # meme: the saved look every person becomes
    refine: tuple[int, int] | None = None     # (run, try) to edit instead of starting over
    prompt: str | None = None                 # pfp only: an owner-edited prompt, sent as is

@dataclass(frozen=True)
class Preview:
    mode: Mode                                # from the item: a SKIN is pfp, a meme is meme
    prompt: str
    images: tuple[Path, ...]                  # in the order the model gets them
    shape: str                                # "square" (pfp) or "auto" (meme)
    tries: int
    estimate_usd: float                       # tries x price; reserved against the cap
    note: str                                 # saved in note.txt (marks refines, edited prompts)
    look: Path | None = None                  # saved as fraug.png when a meme uses a chosen look

@dataclass(frozen=True)
class RunResult:
    item: str
    run: int
    tries: list[Path]
    cost_usd: float

class Engine:
    def __init__(self, *, character: Character, config: Config, library: Library,
                 ledger: Path, model: ImageModel | None = None,
                 make_model: Callable[[], ImageModel] | None = None): ...
        # exactly one of them; make_model runs on the first paid run (the page starts without
        # a key). Changed in T3: two named arguments instead of guessing what a callable is.

    @classmethod
    def load(cls, root: Path, *, character: Character | None = None) -> "Engine":
        """The real setup: settings.require() (stops with "run make init" if missing),
        config.json, character/ (or the one given), library/, data/ledger.jsonl, fal."""

    def add(self, subject: Subject, *, today: date, filename: str = "") -> str:  # a pfp item;
        # an upload has no fingerprint, so it is named after its file (as in V1)
    def add_meme(self, data: bytes, filename: str, *, today: date) -> str:
    def preview(self, job: Job) -> Preview:                     # free; raises ValueError/KeyError
        # works on approved items (the page shows their prompt); only run raises Locked (T3)
    def run(self, job: Job, *, now: datetime | None = None) -> RunResult:  # paid; + CapReached
```

```python
# fraug.engine.model
@dataclass(frozen=True)
class ModelResult:
    images: list[bytes]
    raw: dict = field(default_factory=dict)

ImageModel = Callable[[list[Path], str, int, str], ModelResult]   # today's CallModel, renamed
```

Which rules a pfp prompt uses comes from `sources.rules_for` (already built). The prompt
builders keep their current signatures and wording; only their home changes.

## Behavior that must not change

| What | Pinned by |
|---|---|
| Every prompt, byte for byte | `tests/golden/prompts.json` (50 cases) |
| Cap check before the call; in-flight reservations shared across all runs in the process (batch workers, bake-off candidates) | `test_budget`, `test_generate` (moved) |
| Ledger line: `time, month, model, images, cost_usd, meme` (the `meme` key stays: it's the owner's local history) | `test_budget` |
| Paid even when saving fails; a failed save leaves no half run (staging folder + rename) | `test_generate` (moved) |
| Run folder: `try-N.png`, `note.txt`, `prompt.txt`, `fraug.png` (the chosen look), `response.json` | `test_generate` (moved) |
| `item.json` format, including `"kind": "skin"` | `test_library` (moved) |
| Approved items are locked; only a pfp redo takes an edited prompt; refine needs a note | `test_generate` (moved) |
| `make init`, `make check-init`, `data/settings.json`, the key only ever in `.env` | `test_settings` (moved) |
| Page, MCP tools and batch: same requests, same answers, same errors | `test_server`, `test_mcp_server`, `test_batch` |

## What's removed

- `generate.py`: split into `engine/__init__.py` (Job, Preview, Engine, run) and
  `engine/config.py` (Config, own references).
- `skin_prompt`: replaced by `Engine.preview`. `skin_source` (where a SKIN's figure came from:
  collection, NFT or upload) is a `Subject` kind, not a mode, so it moves to
  `sources.kind_of(meta, character)`; `prescreen` and the engine both read it there.
- `paid_images` and its one test (`test_paid_images_is_capped_and_logged`). Nothing has called it
  since films were removed; it's a second paid path with its own cap check, which is exactly what
  this module exists to stop. **This is the only test dropped.**
- `Library.add_nft` and `Library.add_skin_image`: one `Library.add_subject(subject, ...)`, which
  writes the same `item.json` as before.

## Tech Stack

Python 3.11, stdlib dataclasses, httpx (fal), Pillow, pytest, ruff. No new dependency.

## Commands

```sh
make lint test                               # ruff + all tests, offline
.venv/bin/pytest -q tests/test_engine.py     # the engine alone
make init CAP=10 / make check-init           # unchanged; now python -m fraug.engine init|check
make run                                     # the page, built on Engine.load
make check-character                         # unchanged
```

## Project Structure (changes)

```
src/fraug/engine/
  __init__.py    Engine, Job, Preview, RunResult, Mode, Locked, CapReached; re-exports Config,
                 ImageModel, ModelResult, Library and the budget/settings functions surfaces use
  config.py      Config + own_references   ← generate.py
  model.py       ImageModel, ModelResult    ← generate.py
  fal.py         the fal provider           ← fal_model.py (git mv; imports engine.model)
  prompts.py     prompt builders            ← prompt.py (git mv, unchanged wording)
  budget.py      ← budget.py   (git mv, unchanged)
  settings.py    ← settings.py (git mv, unchanged)
  library.py     ← library.py  (git mv; add_subject)
src/fraug/generate.py, prompt.py, fal_model.py, budget.py, settings.py, library.py   removed
tests/test_engine.py     ← test_generate.py (+ new pfp/meme/preview tests on the robot character)
tests/test_budget.py, test_settings.py, test_library.py, test_prompt.py   imports updated only
tests/test_boundaries.py surfaces use the engine package only; only the engine builds fal
src/fraug/engine/__main__.py  `python -m fraug.engine init|check` (make init / check-init); added
                 at Checkpoint 3: running the settings module directly warned that it was loaded twice
```

Files move with `git mv` so their history follows them.

## Code Style

As in the earlier modules: frozen dataclasses for values, keyword-only arguments, plain-words
error messages that say what to do, docstrings that say why. A surface after this module:

```python
engine = Engine.load(ROOT)
item = engine.add(sources.nft(asset_id, collection, character=engine.character), today=date.today())
shown = engine.preview(Job(item, note=note))       # what the page displays
result = engine.run(Job(item, note=note, tries=1))  # sends exactly `shown`, pays, saves
```

## Testing Strategy

- Every existing test keeps passing; tests that move keep their names (checked by a name diff, as
  in `sources` T8), except the one `paid_images` test named above.
- New in `test_engine.py`, all with a fake `ImageModel`, none reaching the network:
  - the robot fixture character makes a pfp and a meme end to end, and neither prompt mentions
    fraug or frogs (the engine holds no character of its own);
  - a character with no meme templates in `prompts.toml` still makes a meme (engine defaults);
  - `preview` is byte-identical to what `run` sends (prompt, image order, shape, tries), for pfp,
    meme, meme with a look, refine and an edited prompt;
  - `preview` never spends and never writes (the ledger and library are unchanged after it);
  - two engines in one process share one reservation, so together they can't pass the cap;
  - the model factory isn't called until the first paid run.
- A test that `server`, `mcp_server`, `batch` and `bakeoff` import only `fraug.engine` (the
  package), never its inner modules, and none of them calls `load_default()` for a run.
- Golden prompts byte-identical.

## Boundaries

- **Always:** keep spending behavior and the ledger format exactly as they are; build runs in a
  staging folder; inject the character (no global inside the engine); one commit per task.
- **Ask first:** any change to the cap, reservation or ledger; any change to prompt wording;
  renaming anything on disk (`item.json` kinds, run files, `data/` paths).
- **Never:** a paid call in a test; a second paid path outside `Engine.run`; reading or printing
  the fal key; character words (frog, clay) in engine code.

## Success Criteria

- [x] `fraug.engine` exists as above; `generate.py`, `prompt.py`, `fal_model.py`, `budget.py`,
      `settings.py`, `library.py` are gone from `src/fraug/`.
- [x] Every paid image goes through `Engine.run`; `paid_images` is gone.
- [x] `fraug.engine.fal` imports from the engine; no engine module imports `fal`.
- [x] Nothing inside `src/fraug/engine/` calls `load_default()`.
- [x] The robot fixture makes a pfp and a meme through the real `Engine` with a fake model.
- [x] `preview` equals what `run` sends, for every kind of job; the page's prompt view uses it.
- [x] Page, MCP, batch and bake-off build one `Engine` (`Engine.load`) and import only
      `fraug.engine`.
- [x] Golden prompts byte-identical; all tests pass except the one removed on purpose; lint clean.
- [x] Real run with your setup: `make check-init` Ready; the page loads; the redo prompt view
      shows the same prompt as before for an existing SKIN; spend unchanged ($0.00). No paid
      click.

## Out of Scope (Deferred)

- **Other providers** (OpenAI direct, Replicate, local models): the `ImageModel` interface makes
  room; only fal ships. Deferred: no owner need yet.
- **Renaming "SKIN" to "pfp" in the page, on disk and in `item.json`:** the engine speaks
  `pfp`; storage and wording stay "skin" until the owner decides (see Open Questions).
- **Surfaces getting thinner** (server.py's 849 lines, MCP wiring): that's the next module,
  `surfaces`. This module changes them only enough to use `Engine`.
- **Per-character model config** (a pack choosing its model or price): `config.json` stays shared.
- **Async or queued runs:** runs stay synchronous; batch keeps its thread pool.

## Decisions (owner, 2026-12-15)

1. **Keep SKIN.** It's fraug's word: `"kind": "skin"` on disk, "SKIN" on the page, `make_skin`
   in MCP all stay. The engine's mode is still called `pfp` internally.
2. **Drop `paid_images`** and its one test.
3. **Move `library`, `budget` and `settings` into `fraug.engine`**, with `prompt` and `fal_model`.
4. (Found while planning.) `skin_source` moves to `sources.kind_of`, not into `Preview` (see
   What's removed).
