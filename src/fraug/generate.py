"""One run: cap check, paid model call, ledger line, then the tries saved into the library."""

import json
import shutil
import tempfile
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from fraug.budget import check_cap, read_spend, record
from fraug.library import Library, to_png
from fraug.nft import in_collection
from fraug.prompt import build_mutation_prompt, build_prompt, build_refine_prompt


@dataclass(frozen=True)
class ModelResult:
    images: list[bytes]
    raw: dict = field(default_factory=dict)


# (images in order: input first, then references; prompt; how many tries; "auto" or "square")
CallModel = Callable[[list[Path], str, int, str], ModelResult]


@dataclass(frozen=True)
class Config:
    model: str
    price_per_image_usd: float
    tries_per_run: int
    monthly_cap_usd: float
    references: list[Path]
    quality: str | None = None  # GPT Image quality ("medium" is ~1/3 the price of "high")

    @classmethod
    def load(cls, path: Path, *, cap_usd: float) -> "Config":
        """The shared model config plus your own cap, which lives in local settings."""
        data = json.loads(Path(path).read_text())
        root = Path(path).parent
        return cls(
            model=data["model"],
            price_per_image_usd=float(data["price_per_image_usd"]),
            tries_per_run=int(data["tries_per_run"]),
            monthly_cap_usd=float(cap_usd),
            references=own_references(root) or [root / ref for ref in data["references"]],
            quality=data.get("quality"),
        )


def skin_source(meta: dict) -> str:
    """Where a SKIN's figure came from: the shared collection, another NFT, or an upload."""
    if meta.get("source") == "upload":
        return "upload"
    return "collection" if in_collection(meta.get("unit")) else "nft"


def own_references(root: Path) -> list[Path]:
    """Your own fraug pictures in refs/mine/ (gitignored); they replace the shared reference."""
    folder = Path(root) / "refs" / "mine"
    if not folder.is_dir():
        return []
    images = (p for p in folder.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
    return sorted(images)[:4]


class Locked(Exception):
    """The item is approved; nothing may regenerate or change it."""


class CapReached(Exception):
    """The run would take this month's spend past the cap."""


@dataclass(frozen=True)
class RunResult:
    meme_id: str
    run: int
    tries: list[Path]
    cost_usd: float


# Runs may overlap (batches use several workers). The cap stays exact because each run reserves
# its estimate before calling the model; spend already logged + reserved may not pass the cap.
_RUN_LOCK = threading.Lock()
_reserved_usd = 0.0


def _reserve(ledger: Path, config: Config, estimate: float, now: datetime) -> None:
    global _reserved_usd
    with _RUN_LOCK:
        spend = read_spend(ledger, cap_usd=config.monthly_cap_usd, now=now)
        reason = check_cap(replace(spend, spent_usd=spend.spent_usd + _reserved_usd), estimate)
        if reason:
            raise CapReached(reason)
        _reserved_usd += estimate


def _release(estimate: float) -> None:
    global _reserved_usd
    with _RUN_LOCK:
        _reserved_usd = max(0.0, _reserved_usd - estimate)


def skin_prompt(meta: dict, meme_id: str, *, note: str, reference_count: int) -> str:
    """The prompt a SKIN run sends under the rules in force now."""
    return build_mutation_prompt(
        note=note,
        reference_count=reference_count,
        traits=meta["traits"],
        source=skin_source(meta),
        seed=meta.get("fingerprint") or meme_id,
    )


def run(
    library: Library,
    meme_id: str,
    *,
    note: str,
    config: Config,
    ledger: Path,
    call_model: CallModel,
    now: datetime | None = None,
    chosen_fraug: Path | None = None,
    refine: tuple[int, int] | None = None,
    prompt: str | None = None,
) -> RunResult:
    """One paid run. chosen_fraug: a saved pfp every person in a meme becomes (skins ignore it).

    refine=(run, try): edit that earlier try instead of starting over; the note says what changes.
    prompt: a SKIN prompt the owner edited by hand, sent instead of the built one (no refine).
    Every run saves the prompt it sent in prompt.txt.
    """
    now = now or datetime.now()
    input_path = library.input_path(meme_id)
    estimate = config.tries_per_run * config.price_per_image_usd

    meta = library.meta(meme_id)
    if meta.get("approved"):
        raise Locked("This SKIN is approved and locked; it can't be rerun or changed.")
    refs = len(config.references)
    edited = (prompt or "").strip()
    if edited and (refine is not None or meta["kind"] != "skin"):
        raise ValueError("Only a SKIN redo can take an edited prompt.")
    if refine is not None:
        base = library.run_dir(meme_id, refine[0]) / f"try-{refine[1]}.png"
        if not base.is_file():
            raise KeyError(f"Run {refine[0]} has no try {refine[1]}.")
        if not note.strip():
            raise ValueError("Say what to change when refining a try.")
        prompt = build_refine_prompt(note=note)
        images = [base]
        shape = "square" if meta["kind"] == "skin" else "auto"
        note = f"[refine run {refine[0]} try {refine[1]}] {note.strip()}"
    elif meta["kind"] == "skin":
        # The fraug is the base; the NFT figure is absorbed into it as a mutation.
        prompt = edited or skin_prompt(meta, meme_id, note=note, reference_count=refs)
        if edited:
            note = f"[edited prompt] {note.strip()}".strip()
        images = [*config.references, input_path]
        shape = "square"
    elif chosen_fraug is not None:
        # The meme is the base; every person becomes the one chosen fraug.
        prompt = build_prompt(note=note, reference_count=1, chosen=True)
        images = [input_path, chosen_fraug]
        shape = "auto"
    else:
        # The meme is the base; its people are swapped for fraugs.
        prompt = build_prompt(note=note, reference_count=refs)
        images = [input_path, *config.references]
        shape = "auto"
    uses_chosen = refine is None and meta["kind"] != "skin" and chosen_fraug is not None

    _reserve(ledger, config, estimate, now)
    try:
        result = call_model(images, prompt, config.tries_per_run, shape)
        # Paid as soon as images come back, even if saving them fails below.
        cost = len(result.images) * config.price_per_image_usd
        with _RUN_LOCK:
            record(
                ledger,
                now=now,
                model=config.model,
                images=len(result.images),
                cost_usd=cost,
                meme_id=meme_id,
            )
    finally:
        _release(estimate)

    with _RUN_LOCK:  # run numbering and the rename must not interleave
        number = library.next_run(meme_id)
        final = library.run_dir(meme_id, number)
        final.parent.mkdir(parents=True, exist_ok=True)
        # Build the run in a hidden temp folder and rename it in, so a failure leaves no half run.
        staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=final.parent))
        try:
            tries = []
            for i, data in enumerate(result.images, start=1):
                (staging / f"try-{i}.png").write_bytes(to_png(data))
                tries.append(final / f"try-{i}.png")
            (staging / "note.txt").write_text(note)
            (staging / "prompt.txt").write_text(prompt)
            if uses_chosen:
                (staging / "fraug.png").write_bytes(chosen_fraug.read_bytes())
            (staging / "response.json").write_text(json.dumps(result.raw, indent=2))
            staging.rename(final)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
    return RunResult(meme_id=meme_id, run=number, tries=tries, cost_usd=cost)


def paid_images(
    images: list[Path],
    prompt: str,
    *,
    tries: int,
    shape: str,
    config: Config,
    ledger: Path,
    call_model: CallModel,
    label: str,
    now: datetime | None = None,
) -> list[bytes]:
    """One capped, logged model call outside the library (films). Returns PNG bytes per try."""
    with _RUN_LOCK:
        now = now or datetime.now()
        spend = read_spend(ledger, cap_usd=config.monthly_cap_usd, now=now)
        reason = check_cap(spend, tries * config.price_per_image_usd)
        if reason:
            raise CapReached(reason)
        result = call_model(images, prompt, tries, shape)
        cost = len(result.images) * config.price_per_image_usd
        record(
            ledger,
            now=now,
            model=config.model,
            images=len(result.images),
            cost_usd=cost,
            meme_id=label,
        )
        return [to_png(data) for data in result.images]
