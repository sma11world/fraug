"""The engine: one pipeline that makes a picture for any character.

    model.py      ImageModel: what any image provider must do (fal.py is the one shipped)
    fal.py        the fal provider: the only code that spends money
    config.py     config.json, your cap and the character's references
    budget.py     the monthly cap and the ledger of paid calls
    settings.py   your local settings (cap, workers) and the `make init` gate
    library.py    items, runs and tries on disk
    prompts.py    the instructions sent to the image model, built from the character

Spec: spec/SPEC-engine.md.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from fraug.character import Character
from fraug.engine.budget import (
    Spend,
    check_cap,
    estimated_balance,
    read_spend,
    record,
    save_balance,
)
from fraug.engine.config import Config
from fraug.engine.library import Library, Locked, to_png
from fraug.engine.model import ImageModel, ModelResult
from fraug.engine.prompts import build_mutation_prompt, build_prompt, build_refine_prompt
from fraug.engine.settings import KEYS_URL
from fraug.engine.settings import require as require_settings
from fraug.engine.settings import status as setup_status
from fraug.sources import Subject, kind_of, rules_for

__all__ = [
    "KEYS_URL",
    "CapReached",
    "Config",
    "Engine",
    "ImageModel",
    "Job",
    "Library",
    "Locked",
    "Mode",
    "ModelResult",
    "Preview",
    "RunResult",
    "Spend",
    "estimated_balance",
    "fal_for",
    "pfp_prompt",
    "read_spend",
    "require_settings",
    "save_balance",
    "setup_status",
]

Mode = Literal["pfp", "meme"]


class CapReached(Exception):
    """The run would take this month's spend past the cap."""


@dataclass(frozen=True)
class Job:
    """What to make for one library item."""

    item: str
    note: str = ""  # the user's extra direction
    tries: int | None = None  # None: config.tries_per_run
    look: Path | None = None  # meme: a saved pfp every person becomes (pfp items ignore it)
    refine: tuple[int, int] | None = None  # (run, try) to edit instead of starting over
    prompt: str | None = None  # pfp only: an owner-edited prompt, sent instead of the built one


@dataclass(frozen=True)
class Preview:
    """Exactly what a run of a Job sends, and what it saves next to the tries. Free to build."""

    mode: Mode  # a SKIN item is pfp, a meme item is meme
    prompt: str
    images: tuple[Path, ...]  # in the order the model gets them
    shape: str  # "square" (pfp) or "auto" (follow the meme)
    tries: int
    estimate_usd: float  # tries x price; reserved against the cap while the call runs
    note: str  # saved in note.txt (marks refines and edited prompts)
    look: Path | None = None  # saved as fraug.png when a meme run uses a chosen look
    rules: dict[str, str] | None = None  # trait -> rule in the built pfp prompt (rules.json)


@dataclass(frozen=True)
class RunResult:
    item: str
    run: int
    tries: list[Path]
    cost_usd: float


# Runs may overlap (batch workers; one engine per bake-off model). The cap stays exact because
# each run reserves its estimate before calling the model, and the reservations are shared by
# every Engine in the process: spend already logged + reserved may not pass the cap.
_RUN_LOCK = threading.Lock()
_reserved_usd = 0.0


def _reserve(ledger: Path, cap_usd: float, estimate: float, now: datetime) -> None:
    global _reserved_usd
    with _RUN_LOCK:
        spend = read_spend(ledger, cap_usd=cap_usd, now=now)
        reason = check_cap(replace(spend, spent_usd=spend.spent_usd + _reserved_usd), estimate)
        if reason:
            raise CapReached(reason)
        _reserved_usd += estimate


def _release(estimate: float) -> None:
    global _reserved_usd
    with _RUN_LOCK:
        _reserved_usd = max(0.0, _reserved_usd - estimate)


def pfp_prompt(
    character: Character, meta: dict, item: str, *, note: str, reference_count: int
) -> str:
    """The prompt a pfp run of this item sends under the rules in force now: its own
    collection's rules, else the default collection's."""
    return build_mutation_prompt(
        character=character,
        note=note,
        reference_count=reference_count,
        traits=meta["traits"],
        source=kind_of(meta, character),
        seed=meta.get("fingerprint") or item,
        collection=rules_for(meta, character),
    )


def fal_for(config: Config) -> Callable[[], ImageModel]:
    """Builds the fal model for this config when first called (fal is imported only then)."""

    def make() -> ImageModel:
        from fraug.engine.fal import make_fal_model

        extra = {"quality": config.quality} if config.quality else None
        return make_fal_model(config.model, extra_args=extra)

    return make


class Engine:
    """One character's pipeline: preview a run for free, or run it (cap, model, ledger, save).

    Give `model`, or `make_model` to build it on the first paid run (the page starts before
    there is a key)."""

    def __init__(
        self,
        *,
        character: Character,
        config: Config,
        library: Library,
        ledger: Path,
        model: ImageModel | None = None,
        make_model: Callable[[], ImageModel] | None = None,
    ):
        if (model is None) == (make_model is None):
            raise TypeError("Give the engine a model or make_model, not both.")
        self.character = character
        self.config = config
        self.library = library
        self.ledger = Path(ledger)
        self._model = model
        self._make_model = make_model
        self._model_lock = threading.Lock()

    @classmethod
    def load(
        cls, root: Path, *, character: Character | None = None, model: ImageModel | None = None
    ) -> Engine:
        """The real setup in a repo: your settings (stops with "run make init" if missing),
        config.json, character/ (or the one given), library/, data/ledger.jsonl and fal."""
        from fraug.character import load_character
        from fraug.engine.settings import require

        root = Path(root)
        character = character or load_character(root / "character")
        config = Config.load(
            root / "config.json", cap_usd=require(root).monthly_cap_usd, character=character
        )

        return cls(
            character=character,
            config=config,
            library=Library(root / "library"),
            ledger=root / "data" / "ledger.jsonl",
            model=model,
            make_model=None if model else fal_for(config),
        )

    @classmethod
    def offline(cls, root: Path) -> Engine:
        """The real library and character for free commands: needs no `fraug init`, holds no key
        or cap, and can't make a picture."""
        from fraug.character import load_character

        def never(*args, **kwargs):
            raise RuntimeError("this command never makes pictures")

        root = Path(root)
        character = load_character(root / "character")
        return cls(
            character=character,
            config=Config.load(root / "config.json", cap_usd=0, character=character),
            library=Library(root / "library"),
            ledger=root / "data" / "ledger.jsonl",
            model=never,
        )

    def add(self, subject: Subject, *, today: date, filename: str = "") -> str:
        """A pfp item for this subject (an upload needs its file name). Free."""
        return self.library.add_subject(subject, today=today, filename=filename)

    def add_meme(self, data: bytes, filename: str, *, today: date) -> str:
        """A meme item. Free."""
        return self.library.add_meme(data, filename, today=today)

    def model(self) -> ImageModel:
        with self._model_lock:
            if self._model is None:
                self._model = self._make_model()
            return self._model

    def preview(self, job: Job) -> Preview:
        """What a run of `job` would send. Never spends, never writes. Works on approved items
        too (the page shows their prompt); only `run` refuses them."""
        library, config = self.library, self.config
        character = self.character  # one version throughout, even if it's replaced meanwhile
        meta = library.meta(job.item)
        pfp = meta["kind"] == "skin"
        tries = config.tries_per_run if job.tries is None else job.tries
        refs = len(config.references)
        note = job.note
        edited = (job.prompt or "").strip()
        look = None
        rules = None
        if edited and (job.refine is not None or not pfp):
            raise ValueError("Only a SKIN redo can take an edited prompt.")
        if job.refine is not None:
            run, try_number = job.refine
            base = library.run_dir(job.item, run) / f"try-{try_number}.png"
            if not base.is_file():
                raise KeyError(f"Run {run} has no try {try_number}.")
            if not note.strip():
                raise ValueError("Say what to change when refining a try.")
            prompt = build_refine_prompt(character=character, note=note)
            images = [base]
            shape = "square" if pfp else "auto"
            note = f"[refine run {run} try {try_number}] {note.strip()}"
        elif pfp:
            # The character is the base; the figure is absorbed into it.
            prompt = edited or pfp_prompt(
                character, meta, job.item, note=note, reference_count=refs
            )
            if edited:
                note = f"[edited prompt] {note.strip()}".strip()
            else:
                taught = rules_for(meta, character).traits
                rules = {t: taught[t] for t in meta["traits"] if t in taught}
            images = [*config.references, library.input_path(job.item)]
            shape = "square"
        elif job.look is not None:
            # The meme is the base; every person becomes the one chosen look.
            prompt = build_prompt(character=character, note=note, reference_count=1, chosen=True)
            images = [library.input_path(job.item), job.look]
            shape = "auto"
            look = job.look
        else:
            # The meme is the base; its people become the character.
            prompt = build_prompt(character=character, note=note, reference_count=refs)
            images = [library.input_path(job.item), *config.references]
            shape = "auto"
        return Preview(
            mode="pfp" if pfp else "meme",
            prompt=prompt,
            images=tuple(images),
            shape=shape,
            tries=tries,
            estimate_usd=tries * config.price_per_image_usd,
            note=note,
            look=look,
            rules=rules,
        )

    def run(self, job: Job, *, now: datetime | None = None) -> RunResult:
        """One paid run: exactly `preview(job)`, sent once the cap allows it, logged, saved."""
        now = now or datetime.now()
        if self.library.meta(job.item).get("approved"):
            raise Locked("This SKIN is approved and locked; it can't be rerun or changed.")
        shown = self.preview(job)
        price = self.config.price_per_image_usd

        _reserve(self.ledger, self.config.monthly_cap_usd, shown.estimate_usd, now)
        try:
            result = self.model()(list(shown.images), shown.prompt, shown.tries, shown.shape)
            # Paid as soon as images come back, even if saving them fails below.
            cost = len(result.images) * price
            with _RUN_LOCK:
                record(
                    self.ledger,
                    now=now,
                    model=self.config.model,
                    images=len(result.images),
                    cost_usd=cost,
                    meme_id=job.item,
                )
        finally:
            _release(shown.estimate_usd)
        return self._save(job.item, shown, result, cost)

    def _save(self, item: str, shown: Preview, result: ModelResult, cost: float) -> RunResult:
        library = self.library
        with _RUN_LOCK:  # run numbering and the rename must not interleave
            number = library.next_run(item)
            final = library.run_dir(item, number)
            final.parent.mkdir(parents=True, exist_ok=True)
            # Build the run in a hidden temp folder and rename it in: a failure leaves no half run.
            staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=final.parent))
            try:
                tries = []
                for i, data in enumerate(result.images, start=1):
                    (staging / f"try-{i}.png").write_bytes(to_png(data))
                    tries.append(final / f"try-{i}.png")
                (staging / "note.txt").write_text(shown.note)
                (staging / "prompt.txt").write_text(shown.prompt)
                if shown.rules is not None:
                    (staging / "rules.json").write_text(json.dumps(shown.rules))
                if shown.look is not None:
                    (staging / "fraug.png").write_bytes(shown.look.read_bytes())
                (staging / "response.json").write_text(json.dumps(result.raw, indent=2))
                staging.rename(final)
            except BaseException:
                shutil.rmtree(staging, ignore_errors=True)
                raise
        return RunResult(item=item, run=number, tries=tries, cost_usd=cost)
