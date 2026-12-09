"""PAID: make fraug SKINs for random NFTs in the collection that don't have one yet.

    make batch N=100 [WORKERS=4]   # N random assets x 3 tries, several at once; stops at the cap

Every run goes through generate.run, so the cap and the ledger apply. Results show up on the
page under past memes, like any other run.
"""

import argparse
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from fraug.generate import CallModel, CapReached, Config, run
from fraug.library import Library
from fraug.nft import Collection

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class BatchResult:
    fingerprint: str
    ok: bool
    seconds: float
    cost_usd: float = 0.0
    error: str = ""


def batch_skins(
    count: int,
    *,
    library: Library,
    collection: Collection,
    config: Config,
    ledger: Path,
    call_model: CallModel,
    rng: random.Random | None = None,
    now: datetime | None = None,
    workers: int = 1,
    cached_only: bool = False,
    focus: tuple[dict, set, float] | None = None,
    skip: set[str] = frozenset(),
    report=lambda result: None,
) -> list[BatchResult]:
    """SKINs for `count` NFTs that have none yet, `workers` at a time.

    Stops starting new assets once the monthly cap is reached; runs already in flight finish.
    """
    # "Done" means it has at least one run; an item whose run failed is tried again.
    done = {library.meta(i).get("fingerprint") for i in library.list_memes() if library.runs(i)}
    done |= set(skip)  # e.g. already in the shared gallery/
    todo = [a for a in collection.index() if a.fingerprint not in done]
    if cached_only:  # never touch the public image servers during a paid batch
        todo = [a for a in todo if collection.is_cached(a)]
    (rng or random.Random()).shuffle(todo)
    if focus:  # pilot: most picks from assets with any of these traits
        traits_of, wanted, share = focus
        hits = [a for a in todo if wanted & set(traits_of.get(a.fingerprint, []))]
        rest = [a for a in todo if a not in hits]
        n_hits = min(len(hits), round(count * share))
        todo = hits[:n_hits] + rest[: count - n_hits]
    todo = todo[:count]
    stop = threading.Event()
    results: list[BatchResult] = []
    lock = threading.Lock()

    def one(asset) -> None:
        if stop.is_set():
            return
        started = time.monotonic()
        try:
            image, traits = collection.fetch(asset)
            item = library.add_nft(
                image,
                fingerprint=asset.fingerprint,
                unit=asset.unit,
                traits=traits,
                today=(now or datetime.now()).date(),
            )
            outcome = run(
                library,
                item,
                note="",
                config=config,
                ledger=ledger,
                call_model=call_model,
                now=now,
            )
            result = BatchResult(
                asset.fingerprint, True, time.monotonic() - started, outcome.cost_usd
            )
        except CapReached as error:
            stop.set()
            result = BatchResult(
                asset.fingerprint, False, 0.0, error=f"stopped at the cap: {error}"
            )
        except Exception as error:  # noqa: BLE001 - keep going, report it
            result = BatchResult(
                asset.fingerprint, False, time.monotonic() - started, error=str(error)
            )
        with lock:
            results.append(result)
            report(result)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(one, todo))
    return results


def prefetch(
    count: int,
    *,
    library: Library,
    collection: Collection,
    delay_s: float = 4.0,
    sleep=time.sleep,
    report=print,
) -> int:
    """Download NFT images + traits for up to `count` NFTs without a SKIN yet, one at a
    time with a pause between, so the public servers don't rate-limit us. Free."""
    done = {library.meta(i).get("fingerprint") for i in library.list_memes()}
    todo = [
        a for a in collection.index() if a.fingerprint not in done and not collection.is_cached(a)
    ]
    fetched = 0
    for asset in todo[:count]:
        try:
            collection.fetch(asset)
            fetched += 1
            report(f"{asset.fingerprint}  cached ({fetched})")
        except Exception as error:  # noqa: BLE001 - skip it; a later prefetch tries again
            report(f"{asset.fingerprint}  skipped: {str(error)[:100]}")
        sleep(delay_s)
    return fetched


def rerun_pending(
    *,
    library: Library,
    config: Config,
    ledger: Path,
    call_model: CallModel,
    workers: int = 1,
    now: datetime | None = None,
    report=lambda result: None,
) -> list[BatchResult]:
    """A fresh plain run for every SKIN that has tries but no approved pick.

    Approved items are never touched: approval is re-checked right before each run, so items
    approved while this is running are skipped too. Earlier runs stay in place.
    """

    def pending(item_id: str) -> bool:
        meta = library.meta(item_id)
        return (
            meta["kind"] == "skin"
            and bool(library.runs(item_id))
            and not meta.get("approved")
            and not meta.get("aside")
        )

    todo = [i for i in library.list_memes() if pending(i)]
    stop = threading.Event()
    results: list[BatchResult] = []
    lock = threading.Lock()

    def one(item_id: str) -> None:
        if stop.is_set() or not pending(item_id):
            return
        fingerprint = library.meta(item_id).get("fingerprint", item_id)
        started = time.monotonic()
        try:
            outcome = run(
                library,
                item_id,
                note="",
                config=config,
                ledger=ledger,
                call_model=call_model,
                now=now,
            )
            result = BatchResult(fingerprint, True, time.monotonic() - started, outcome.cost_usd)
        except CapReached as error:
            stop.set()
            result = BatchResult(fingerprint, False, 0.0, error=f"stopped at the cap: {error}")
        except Exception as error:  # noqa: BLE001 - keep going, report it
            result = BatchResult(fingerprint, False, time.monotonic() - started, error=str(error))
        with lock:
            results.append(result)
            report(result)

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(one, todo))
    return results


def _pilot_focus() -> tuple[dict, set, float]:
    import json

    from fraug.playbook import TROUBLE

    traits_of = json.loads((ROOT / "data" / "nft" / "traits-all.json").read_text())
    return traits_of, set(TROUBLE), 0.7


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("count", type=int, nargs="?", default=0)
    parser.add_argument(
        "--rerun-pending",
        action="store_true",
        help="fresh run for every unapproved SKIN in review (approved ones are never touched)",
    )
    parser.add_argument("--workers", type=int, help="runs at the same time (default: make init)")
    parser.add_argument("--tries", type=int, help="tries per NFT (default: from config)")
    parser.add_argument(
        "--prefetch", action="store_true", help="free: slowly download images for COUNT NFTs"
    )
    parser.add_argument(
        "--cached-only", action="store_true", help="only NFTs whose image is downloaded"
    )
    parser.add_argument(
        "--pilot",
        action="store_true",
        help="70%% of picks from NFTs with playbook trouble traits",
    )
    args = parser.parse_args()

    from fraug.fal_model import make_fal_model
    from fraug.nft import make_collection
    from fraug.settings import require

    settings = require()
    config = Config.load(ROOT / "config.json", cap_usd=settings.monthly_cap_usd)
    if args.workers is None:
        args.workers = settings.workers
    if args.tries:
        config = replace(config, tries_per_run=args.tries)

    def report(r: BatchResult) -> None:
        status = f"ok  ${r.cost_usd:.2f}" if r.ok else f"FAILED {r.error}"
        print(f"{r.fingerprint}  {r.seconds:5.1f}s  {status}", flush=True)

    if args.prefetch:
        from fraug.nft import make_collection

        n = prefetch(
            args.count,
            library=Library(ROOT / "library"),
            collection=make_collection(ROOT / "data" / "nft"),
            report=lambda line: print(line, flush=True),
        )
        print(f"done: {n} images cached")
        return
    if args.rerun_pending:
        results = rerun_pending(
            library=Library(ROOT / "library"),
            config=config,
            ledger=ROOT / "data" / "ledger.jsonl",
            call_model=make_fal_model(
                config.model, extra_args={"quality": config.quality} if config.quality else None
            ),
            workers=args.workers,
            report=report,
        )
        ok = [r for r in results if r.ok]
        print(f"done: {len(ok)}/{len(results)} ok, ${sum(r.cost_usd for r in ok):.2f}")
        return
    results = batch_skins(
        args.count,
        library=Library(ROOT / "library"),
        collection=make_collection(ROOT / "data" / "nft"),
        config=config,
        ledger=ROOT / "data" / "ledger.jsonl",
        call_model=make_fal_model(
            config.model, extra_args={"quality": config.quality} if config.quality else None
        ),
        workers=args.workers,
        cached_only=args.cached_only,
        focus=_pilot_focus() if args.pilot else None,
        skip={p.stem for p in (ROOT / "gallery").glob("*.webp")},
        report=report,
    )
    ok = [r for r in results if r.ok]
    if ok:
        avg = sum(r.seconds for r in ok) / len(ok)
        spent = sum(r.cost_usd for r in ok)
        print(f"done: {len(ok)}/{len(results)} ok, ${spent:.2f}, average {avg:.1f}s per asset")


if __name__ == "__main__":
    main()
