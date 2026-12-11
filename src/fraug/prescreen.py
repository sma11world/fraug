"""Claude as first reviewer: list SKINs waiting for review, record Claude's verdicts, score them.

    python -m fraug.prescreen list [--limit 20]       # what to look at (JSON, one item per line)
    python -m fraug.prescreen record ITEM --run N --try T --verdict pass|redo
                              [--reasons eyes,background] [--note "..."]
    python -m fraug.prescreen score                    # how often Claude agreed with you
    python -m fraug.prescreen list --backtest 30       # decided runs, verdicts hidden
    python -m fraug.prescreen record ITEM --run N --verdict ... --backtest
    python -m fraug.prescreen score --backtest         # agreement on those, right away

Free and offline: nothing here calls a model. Claude looks at the images itself and records what
it saw. Verdicts are only suggestions: the REVIEW tab shows them (a redo verdict pre-marks the
card and ticks its reason chips) and a person still approves or redoes. They are kept apart from
your own rejects, so `make rules` learns only from people.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from fraug.generate import skin_source
from fraug.library import Library
from fraug.playbook import REASONS, kept_traits, trait_rules, variant_rules

ROOT = Path(__file__).resolve().parents[2]
VERDICTS = ("pass", "redo")
NOTE_MAX = 300


def latest(meta: dict, run: int | None = None) -> dict | None:
    """Claude's newest verdict, optionally only if it is about that run."""
    log = meta.get("prescreens") or []
    if not log:
        return None
    if run is not None and log[-1]["run"] != run:
        return None
    return log[-1]


def _waiting(library: Library, item_id: str) -> bool:
    meta = library.meta(item_id)
    return (
        meta["kind"] == "skin"
        and bool(library.runs(item_id))
        and not meta.get("approved")
        and not meta.get("aside")
    )


def pending(library: Library, limit: int = 20) -> list[dict]:
    """SKINs waiting for review whose newest run Claude hasn't judged yet, oldest first."""
    out = []
    for item_id in sorted(library.list_memes()):
        if not _waiting(library, item_id):
            continue
        meta = library.meta(item_id)
        run = library.runs(item_id)[-1]
        if latest(meta, run):
            continue
        out.append(_card(library, item_id, meta, run))
        if len(out) >= limit:
            break
    return out


def _card(library: Library, item_id: str, meta: dict, run: int) -> dict:
    """Everything Claude needs to judge one run: images, traits and the rules they trigger."""
    traits = meta.get("traits") or []
    return {
        "item": item_id,
        "label": meta.get("fingerprint") or item_id,
        "source": skin_source(meta),
        "figure": str(library.input_path(item_id)),
        "run": run,
        "tries": [str(p) for p in library.tries(item_id, run)],
        "traits": kept_traits(traits),
        "trait_rules": trait_rules(traits),
        "variant_rules": variant_rules(traits, meta.get("fingerprint") or item_id),
    }


def record(
    library: Library,
    item_id: str,
    *,
    run: int,
    try_number: int,
    verdict: str,
    reasons: list[str] = (),
    note: str = "",
    now: datetime | None = None,
) -> dict:
    """Store one verdict on the item. Raises ValueError for anything that doesn't fit."""
    meta = library.meta(item_id)
    if meta["kind"] != "skin":
        raise ValueError(f"{item_id} isn't a SKIN.")
    if meta.get("approved"):
        raise ValueError(f"{item_id} is already approved; nothing to screen.")
    if not (library.run_dir(item_id, run) / f"try-{try_number}.png").is_file():
        raise ValueError(f"{item_id} has no run {run} try {try_number}.")
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    reasons = [r.strip() for r in reasons if r.strip()]
    unknown = [r for r in reasons if r not in REASONS]
    if unknown:
        raise ValueError(f"unknown reason(s) {unknown}; use {', '.join(REASONS)}")
    if verdict == "redo" and not reasons:
        raise ValueError("a redo needs at least one reason")
    if verdict == "pass":
        reasons = []
    entry = {
        "run": run,
        "try": try_number,
        "verdict": verdict,
        "reasons": reasons,
        "note": note.strip()[:NOTE_MAX],
        "at": (now or datetime.now()).isoformat(timespec="seconds"),
    }
    meta.setdefault("prescreens", []).append(entry)
    library._write_meta(item_id, meta)
    return entry


# --- backtest: judge runs people already decided, without seeing what they decided ----------


def backtest_sample(library: Library, n: int, seed: int = 0, since: str = "") -> list[dict]:
    """A fixed random sample of decided runs, about half passed and half redone if possible.

    since (YYYY-MM-DD): only runs made that day or later. Use the date of the newest playbook
    version, so Claude is graded against decisions made under the rules it is reading."""
    import random

    passed, redone = [], []
    for item_id in library.list_memes():
        meta = library.meta(item_id)
        if meta["kind"] != "skin":
            continue
        for run in library.runs(item_id):
            human = _human(meta, run)
            first = library.run_dir(item_id, run) / "try-1.png"
            if not human or not first.is_file():
                continue
            if since and datetime.fromtimestamp(first.stat().st_mtime).date().isoformat() < since:
                continue
            (passed if human[0] == "pass" else redone).append((item_id, run))
    rng = random.Random(seed)
    rng.shuffle(passed)
    rng.shuffle(redone)
    half = min(len(redone), n // 2)
    chosen = redone[:half] + passed[: n - half]
    rng.shuffle(chosen)
    return [_card(library, item, library.meta(item), run) for item, run in chosen]


def record_backtest(log: Path, item_id: str, run: int, verdict: str, reasons: list[str]) -> None:
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        f.write(json.dumps({"item": item_id, "run": run, "verdict": verdict, "reasons": reasons}))
        f.write("\n")


def _human(meta: dict, run: int) -> tuple[str, list[str]] | None:
    """What a person decided about that run: ("pass"|"redo", reasons), or None if undecided."""
    for reject in meta.get("rejects", []):
        if reject["run"] == run:
            return "redo", reject["reasons"]
    pick = meta.get("approved") or meta.get("previously_approved")
    if pick:
        if pick["run"] == run:
            return "pass", []
        if pick["run"] > run:
            return "redo", []
    return None


def _tally(verdicts: list[tuple[str, int, dict]], library: Library) -> dict:
    """Claude's verdicts (item, run, entry) next to what people decided on the same runs."""
    matrix = {"pass/pass": 0, "pass/redo": 0, "redo/pass": 0, "redo/redo": 0}
    undecided, misses = 0, []
    for item_id, run, entry in verdicts:
        human = _human(library.meta(item_id), run)
        if human is None:
            undecided += 1
            continue
        matrix[f"{entry['verdict']}/{human[0]}"] += 1
        if entry["verdict"] != human[0]:
            misses.append(
                {
                    "item": item_id,
                    "run": run,
                    "claude": entry["verdict"],
                    "claude_reasons": entry.get("reasons", []),
                    "human_reasons": human[1],
                    "note": entry.get("note", ""),
                }
            )
    decided = sum(matrix.values())
    agree = matrix["pass/pass"] + matrix["redo/redo"]
    return {
        "decided": decided,
        "agreement": round(agree / decided, 3) if decided else None,
        "matrix": matrix,  # claude/human
        "undecided": undecided,
        "misses": sorted(misses, key=lambda m: (m["item"], m["run"])),
    }


def score(library: Library) -> dict:
    """Claude's live verdicts next to the decisions people made later on the same runs."""
    verdicts = [
        (item_id, entry["run"], entry)
        for item_id in library.list_memes()
        for entry in library.meta(item_id).get("prescreens") or []
    ]
    return _tally(verdicts, library)


def score_backtest(library: Library, log: Path) -> dict:
    """The same report for the backtest log (the newest verdict per run counts)."""
    newest = {}
    if log.is_file():
        for line in log.read_text().splitlines():
            entry = json.loads(line)
            newest[(entry["item"], entry["run"])] = entry
    return _tally([(item, run, e) for (item, run), e in sorted(newest.items())], library)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="SKINs waiting for Claude's look")
    listing.add_argument("--limit", type=int, default=20)
    listing.add_argument("--backtest", type=int, metavar="N", help="N runs people already decided")
    listing.add_argument("--since", default="", help="backtest: only runs from YYYY-MM-DD on")
    rec = sub.add_parser("record", help="store one verdict")
    rec.add_argument("item")
    rec.add_argument("--run", type=int, required=True)
    rec.add_argument("--try", dest="try_number", type=int, default=1)
    rec.add_argument("--verdict", choices=VERDICTS, required=True)
    rec.add_argument("--reasons", default="", help=f"comma list of {', '.join(REASONS)}")
    rec.add_argument("--note", default="")
    rec.add_argument("--backtest", action="store_true", help="a verdict on a backtest run")
    scoring = sub.add_parser("score", help="agreement with the people who reviewed")
    scoring.add_argument("--backtest", action="store_true")
    args = parser.parse_args(argv)

    library = Library(ROOT / "library")
    log = ROOT / "data" / "prescreen-backtest.jsonl"
    if args.command == "list" and args.backtest:
        for card in backtest_sample(library, args.backtest, since=args.since):
            print(json.dumps(card))
        return 0
    if args.command == "record" and args.backtest:
        reasons = [r for r in args.reasons.split(",") if r]
        record_backtest(log, args.item, args.run, args.verdict, reasons)
        return 0
    if args.command == "score" and args.backtest:
        print(json.dumps(score_backtest(library, log), indent=1))
        return 0
    if args.command == "list":
        items = pending(library, args.limit)
        for item in items:
            print(json.dumps(item))
        print(f"# {len(items)} waiting", file=sys.stderr)
        return 0
    if args.command == "record":
        try:
            entry = record(
                library,
                args.item,
                run=args.run,
                try_number=args.try_number,
                verdict=args.verdict,
                reasons=args.reasons.split(","),
                note=args.note,
            )
        except (ValueError, KeyError) as error:
            print(f"not recorded: {error}", file=sys.stderr)
            return 1
        print(json.dumps({"item": args.item, **entry}))
        return 0
    result = score(library)
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
