"""Studio: everything a person can ask fraug to do, shared by every surface.

The page and the chat tools call these methods and only translate: requests in, answers and
errors out. Nothing here knows HTTP or JSON-RPC. Every paid picture is one Engine.run.

Errors, each with a message meant for the person:
    NotFound          no such item, run, try or file
    ValueError        bad input (plain words say what to fix)
    Locked            the SKIN is approved; it can't change
    CapReached        this month's cap would be passed
    ModelFailed       the image model failed (its own words follow)
    ChainUnreachable  Koios or IPFS didn't answer
    NotConfigured     no NFT collection to look things up in
"""

from __future__ import annotations

import json
import re
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from PIL import Image

from fraug import sources
from fraug.character import (
    Character,
    CharacterError,
    load_character,
    load_default,
    pack_stamp,
)
from fraug.engine import (
    CapReached,
    Config,
    Engine,
    ImageModel,
    Job,
    Library,
    Locked,
    RunResult,
    Spend,
    fal_for,
    read_spend,
)
from fraug.gallery import Gallery
from fraug.sources.cardano import Collection

__all__ = [
    "CapReached",
    "ChainUnreachable",
    "Locked",
    "ModelFailed",
    "NotConfigured",
    "NotFound",
    "Studio",
]

# A saved try: <item>/runs/<n>/try-<k>.png. Only those can become the look memes use.
_TRY_FILE = re.compile(r"^[^/]+/runs/\d{3}/try-\d+\.png$")
CHOSEN: Literal["chosen"] = "chosen"
NEUTRAL_ACCENT = "#5b6472"  # the page's colour for a character without `accent`


def matches(item: str, meta: dict, q: str) -> bool:
    """Search by any part of the fingerprint, the unit hex or the item id."""
    haystack = " ".join([item, meta.get("fingerprint") or "", meta.get("unit") or ""])
    return q in haystack.lower()


@contextmanager
def _as_png(picture: Path | None) -> Iterator[Path | None]:
    """A picture the engine can use as a look: a shared SKIN is WebP, and runs save PNG."""
    if picture is None or picture.suffix == ".png":
        yield picture
        return
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / f"{picture.stem}.png"
        with Image.open(picture) as image:
            image.convert("RGB").save(copy, "PNG")
        yield copy


class NotFound(Exception):
    """No such item, run, try or file."""


class ModelFailed(Exception):
    """The image model failed; the message carries its own words."""


class ChainUnreachable(Exception):
    """Koios or IPFS didn't answer."""


class NotConfigured(Exception):
    """There is no NFT collection to look things up in."""


class Studio:
    def __init__(self, engine: Engine, *, collection: Collection | None, data_dir: Path):
        self.engine = engine
        self.collection = collection
        self.data_dir = Path(data_dir)
        self.look_file = self.data_dir / "fraug.json"  # the look memes use (a saved try)
        self._seen = (self.character.root, pack_stamp(self.character.root))
        self._refresh_lock = threading.Lock()

    @classmethod
    def load(cls, root: Path) -> Studio:
        """The real setup: Engine.load (stops with "run make init" if needed) and the active
        collection."""
        from fraug.sources.registry import make_active_collection

        root = Path(root)
        return cls(
            Engine.load(root), collection=make_active_collection(root), data_dir=root / "data"
        )

    @classmethod
    def build(
        cls,
        *,
        library_root: Path,
        ledger: Path,
        config: Config,
        model: ImageModel | None = None,
        character: Character | None = None,
        collection: Collection | None = None,
    ) -> Studio:
        """From parts (tests, tools): fal is built on the first paid run unless a model is
        given; the character defaults to character/."""
        engine = Engine(
            character=character or load_default(),
            config=config,
            library=Library(library_root),
            ledger=ledger,
            model=model,
            make_model=None if model else fal_for(config),
        )
        return cls(engine, collection=collection, data_dir=Path(ledger).parent)

    @classmethod
    def offline(cls, root: Path) -> Studio:
        """The real library and character with no key, cap or model, for free commands."""
        return cls(Engine.offline(root), collection=None, data_dir=Path(root) / "data")

    @property
    def character(self) -> Character:
        return self.engine.character

    @property
    def library(self):
        return self.engine.library

    @property
    def config(self):
        return self.engine.config

    @property
    def slug(self) -> str:
        """The collection being worked on, or the character's default one ("" if it has none)."""
        policy = self.collection.policy if self.collection else None
        own = sources.collection_of(policy, self.character)
        return own.slug if own else self.character.default_collection

    def refresh(self) -> None:
        """Use the pack as it is on disk now, if it changed (a rule saved here, by another
        process or by git). Raises ValueError, before anything is paid, if it isn't valid."""
        with self._refresh_lock:
            old = self.character
            now = (old.root, pack_stamp(old.root))
            if now == self._seen:
                return
            if old.root == self._seen[0]:
                try:
                    new = load_character(old.root)
                except CharacterError as error:
                    raise ValueError(
                        f"The character's files have a problem, so nothing was made:\n{error}"
                    ) from error
                if self.config.references == list(old.references):  # not your own pictures
                    self.engine.config = replace(self.config, references=list(new.references))
                self.engine.character = new
            self._seen = now

    def known(self, item: str) -> None:
        try:
            self.library.meme_dir(item)
        except KeyError as error:
            raise NotFound(str(error.args[0])) from error

    # --- adding (free) -----------------------------------------------------------------
    def add_nft(self, text: str | None = None, *, random: bool = False) -> str:
        """An NFT by any ID form (or a random one of the collection). Free lookup."""
        if self.collection is None:
            raise NotConfigured("No NFT collection configured.")
        try:
            if random:
                subject = sources.random_nft(self.collection, character=self.character)
            else:
                subject = sources.nft(text or "", self.collection, character=self.character)
        except ValueError:
            raise
        except Exception as error:  # noqa: BLE001 - network trouble with Koios or IPFS
            raise ChainUnreachable(f"Couldn't reach the blockchain or IPFS: {error}") from error
        return self.engine.add(subject, today=date.today())

    def add_upload(self, data: bytes, filename: str, *, reuse: bool = False) -> str:
        """Any picture to make a SKIN of (stays local, never in the gallery). With reuse, the
        same picture opens the item it made before, as an NFT does."""
        if reuse and (earlier := self.library.find_upload(data)):
            return earlier
        return self.engine.add(sources.upload(data), filename=filename, today=date.today())

    def add_meme(self, data: bytes, filename: str) -> str:
        return self.engine.add_meme(data, filename, today=date.today())

    # --- making (paid) -----------------------------------------------------------------
    def make(
        self,
        item: str,
        *,
        note: str = "",
        refine: tuple[int, int] | None = None,
        prompt: str | None = None,
        tries: int | None = None,
        look: Path | None | Literal["chosen"] = CHOSEN,
        record: bool = True,
    ) -> RunResult:
        """One paid run. SKINs make one try unless told otherwise (they come out alike); memes
        make the configured tries and use the chosen look (or the look given).

        Redoing a SKIN records the run it replaces, with the note, once the new run is saved:
        that's what teaching learns from. record=False when the caller already recorded why."""
        self.known(item)
        self.refresh()
        skin = self.library.meta(item)["kind"] == "skin"
        if tries is None and skin:
            tries = 1
        runs = self.library.runs(item)
        replaced = refine[0] if refine else runs[-1] if runs else None
        chosen = self.look() if look == CHOSEN else look
        try:
            with _as_png(chosen) as picture:
                job = Job(item, note, tries, look=picture, refine=refine, prompt=prompt)
                result = self.engine.run(job)
        except KeyError as error:
            raise NotFound(str(error.args[0])) from error
        except (Locked, CapReached, ValueError):
            raise
        except Exception as error:  # noqa: BLE001 - the model's own words are the useful message
            raise ModelFailed(f"The image model failed: {type(error).__name__}: {error}") from error
        if record and skin and replaced is not None:
            self.library.record_reject(item, [], run=replaced, note=note)
        return result

    def prompt(self, item: str) -> dict:
        """The prompt the next redo sends under today's rules, and the latest run's own."""
        self.known(item)
        self.refresh()
        if self.library.meta(item)["kind"] != "skin":
            raise ValueError("Prompts can be edited for SKINs only.")
        runs = self.library.runs(item)
        saved = self.library.run_dir(item, runs[-1]) / "prompt.txt" if runs else None
        return {
            "current": self.engine.preview(Job(item)).prompt,
            "last": saved.read_text() if saved and saved.is_file() else None,
        }

    # --- the look memes use ------------------------------------------------------------
    def look(self) -> Path | None:
        """The saved try every person in a meme becomes, or None for the character's plain
        look (character.plain)."""
        if not self.look_file.exists():
            return None
        path = self.library.root / json.loads(self.look_file.read_text())["file"]
        return path if path.is_file() else None

    def choose_look(self, path: Path | None) -> Path | None:
        """Make a saved try the look memes use; None goes back to the plain look."""
        if path is None:
            self.look_file.unlink(missing_ok=True)
            return None
        root = self.library.root.resolve()
        path = Path(path).resolve()
        relative = path.relative_to(root).as_posix() if path.is_relative_to(root) else ""
        if not _TRY_FILE.match(relative) or not path.is_file():
            raise NotFound("Pick one of your saved tries.")
        self.look_file.parent.mkdir(parents=True, exist_ok=True)
        self.look_file.write_text(json.dumps({"file": relative}))
        return path

    # --- reading -----------------------------------------------------------------------
    def approved_try(self, item: str) -> Path | None:
        pick = self.library.meta(item).get("approved")
        if not pick:
            return None
        path = self.library.run_dir(item, pick["run"]) / f"try-{pick['try']}.png"
        return path if path.is_file() else None

    @property
    def root(self) -> Path:
        """The repo this library belongs to: its galleries are the shared ones (a test's are its
        own, whatever character it loads)."""
        return Path(self.library.root).parent

    def gallery_for(self, meta: dict) -> Gallery | None:
        """Where this SKIN is shared: the gallery of its collection, if it's one of the
        character's. None for other NFTs and uploads, which stay on this machine."""
        if meta.get("source") == "upload":
            return None
        own = sources.collection_of(meta.get("unit"), self.character)
        return Gallery.at(own.slug, self.root) if own else None

    def shared_skin(self, meta: dict) -> Path | None:
        """The SKIN of this NFT in its collection's shared gallery."""
        gallery = self.gallery_for(meta)
        return gallery.picture(meta["fingerprint"]) if gallery else None

    def skin_image(self, item: str) -> Path | None:
        """The best SKIN there is: your approved try, the shared one, then your newest try."""
        found = self.approved_try(item) or self.shared_skin(self.library.meta(item))
        if found:
            return found
        runs = self.library.runs(item)
        tries = self.library.tries(item, runs[-1]) if runs else []
        return tries[0] if tries else None

    def words(self) -> dict:
        """What the page says about the character: every word and the colour, from character/.

        Reasons are a list so the review chips keep rules.toml's order."""
        c = self.character
        return {
            "name": c.name,
            "one": c.one,
            "description": c.description,
            "note_example": c.note_example,
            "plain": c.plain,
            "accent": c.accent or NEUTRAL_ACCENT,
            "collections": len(c.collections),  # 0: the page hides what needs one
            "reasons": [{"key": k, "label": r.label} for k, r in c.reasons.items()],
            "quick_notes": [{"label": q.label, "text": q.text} for q in c.quick_notes],
        }

    def spend(self, now: datetime | None = None) -> Spend:
        return read_spend(
            self.engine.ledger, cap_usd=self.config.monthly_cap_usd, now=now or datetime.now()
        )
