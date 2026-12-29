"""PAID: run candidate models on the sample memes; write out/bakeoff.html to compare at full size.

    make bakeoff ARGS="--dry-run"     # show the plan and estimate, spend nothing
    make bakeoff ARGS="--max-usd 2"   # run, stopping before any call that would pass $2

Every call goes through the engine (Engine.run), so your monthly cap and the ledger apply.
Tries are kept in data/bakeoff/ (gitignored, not throwaway: they were paid for).
"""

import argparse
import html
import os
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from fraug.engine import CapReached, Config, Engine, Job, Library, fal_for

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Candidate:
    label: str
    model: str
    price_per_image_usd: float  # estimate from fal's model page, Nov 2026


CANDIDATES = [
    Candidate("Nano Banana 2.1", "google/nano-banana-2.1/edit", 0.045),
    Candidate("GPT Image 2.5 (high)", "openai/gpt-image-2.5/flare/edit", 0.07),
    Candidate("FLUX.2 [dev]", "fal-ai/flux-2/edit", 0.036),
]


@dataclass
class Cell:
    candidate: Candidate
    meme: Path
    tries: list[Path]
    error: str = ""


def slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-")


def engine_for(
    candidate: Candidate,
    config: Config,
    character,
    root: Path,
    ledger: Path,
    *,
    make_model=lambda cfg: fal_for(replace(cfg, quality=None)),
) -> Engine:
    """One engine per candidate model, its tries in data/bakeoff/<label>/. Every engine in the
    process shares one cap, so the bake-off can't pass your monthly cap however many models."""
    cfg = replace(config, model=candidate.model, price_per_image_usd=candidate.price_per_image_usd)
    return Engine(
        character=character,
        config=cfg,
        library=Library(root / "data" / "bakeoff" / slug(candidate.label)),
        ledger=ledger,
        make_model=make_model(cfg),
    )


def plan(samples: list[Path], config: Config) -> float:
    return sum(c.price_per_image_usd * config.tries_per_run * len(samples) for c in CANDIDATES)


def write_page(cells: list[Cell], samples: list[Path], out: Path) -> None:
    rel = lambda p: os.path.relpath(p, out.parent)  # noqa: E731
    parts = [
        "<!doctype html><meta charset=utf-8><title>fraug bake-off</title>",
        "<style>body{font:15px system-ui;margin:16px;background:#f4f4f0;color:#222}"
        "h2{margin-top:40px}h3{margin:16px 0 6px}.row{display:flex;gap:12px;overflow-x:auto}"
        "figure{margin:0}img{display:block;max-height:640px;border:1px solid #ccc}"
        "figcaption{font-size:12px;color:#666}.err{color:#b00}</style>",
        "<h1>fraug bake-off</h1><p>Click any image to open it at full size.</p>",
    ]
    for meme in samples:
        parts.append(f"<h2>{html.escape(meme.name)}</h2>")
        parts.append(f'<h3>Original</h3><a href="{rel(meme)}"><img src="{rel(meme)}"></a>')
        for cell in (c for c in cells if c.meme == meme):
            parts.append(f"<h3>{html.escape(cell.candidate.label)}</h3>")
            if cell.error:
                parts.append(f'<p class="err">{html.escape(cell.error)}</p>')
            parts.append('<div class="row">')
            for i, path in enumerate(cell.tries, 1):
                parts.append(
                    f'<figure><a href="{rel(path)}"><img src="{rel(path)}"></a>'
                    f"<figcaption>try {i}</figcaption></figure>"
                )
            parts.append("</div>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--max-usd", type=float, default=2.0)
    args = parser.parse_args()

    base = Engine.load(ROOT)  # your settings, config.json and the character; spends nothing
    character, config = base.character, base.config
    samples = sorted(p for p in (ROOT / "samples").iterdir() if not p.name.startswith("."))
    estimate = plan(samples, config)
    print(f"{len(CANDIDATES)} models x {len(samples)} memes x {config.tries_per_run} tries")
    print(f"estimated ${estimate:.2f} (stop at ${args.max_usd:.2f})")
    if args.dry_run:
        return

    ledger = ROOT / "data" / "ledger.jsonl"
    spent, cells = 0.0, []
    for candidate in CANDIDATES:
        engine = engine_for(candidate, config, character, ROOT, ledger)
        cfg = engine.config
        for meme in samples:
            cell = Cell(candidate, meme, [])
            cells.append(cell)
            next_cost = cfg.price_per_image_usd * cfg.tries_per_run
            if spent + next_cost > args.max_usd:
                cell.error = f"skipped: would pass the ${args.max_usd:.2f} bake-off limit"
                print(f"{candidate.label} / {meme.name}: {cell.error}")
                continue
            meme_id = engine.add_meme(meme.read_bytes(), meme.name, today=date.today())
            try:
                result = engine.run(Job(meme_id))
            except CapReached as error:
                cell.error = str(error)
            except Exception as error:  # noqa: BLE001 - report every failure on the page
                cell.error = f"{type(error).__name__}: {error}"
            else:
                cell.tries = result.tries
                spent += result.cost_usd
            print(f"{candidate.label} / {meme.name}: {cell.error or 'ok'}  (${spent:.2f} so far)")
            write_page(cells, samples, ROOT / "out" / "bakeoff.html")

    print(f"done: ~${spent:.2f} logged. Open out/bakeoff.html")


if __name__ == "__main__":
    main()
