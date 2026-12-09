import random
from datetime import date, datetime

from conftest import png_bytes
from test_nft import FP_23, FP_26, FakeChain

from fraug.batch import batch_skins
from fraug.generate import Config, ModelResult
from fraug.library import Library
from fraug.nft import Collection


def fake_model(images, prompt, num_images, shape="auto"):
    return ModelResult(images=[png_bytes() for _ in range(num_images)])


def setup(tmp_path, cap=20.0):
    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    chain = FakeChain()
    return (
        Library(tmp_path / "library"),
        Collection(tmp_path / "skin", get_json=chain.get_json, get_bytes=chain.get_bytes),
        Config("fake/model", 0.07, 3, cap, [ref]),
        tmp_path / "ledger.jsonl",
    )


def test_batch_makes_new_random_skins_and_skips_ones_already_done(tmp_path):
    library, collection, config, ledger = setup(tmp_path)
    done = library.add_nft(png_bytes(), fingerprint=FP_23, unit="x", traits=[], today=date.today())
    library.run_dir(done, 1).mkdir(parents=True)  # it has a run, so it counts as done
    results = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
    )
    done = [r for r in results if r.ok]
    assert [r.fingerprint for r in done] == [FP_26]  # FP_23 already had an item
    assert len(results) == 1  # the collection only had one left


def test_batch_stops_at_the_cap(tmp_path):
    library, collection, config, ledger = setup(tmp_path, cap=0.25)
    results = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
    )
    assert [r.ok for r in results] == [True, False]
    assert "cap" in results[1].error


def test_batch_with_workers_still_stops_at_the_cap(tmp_path):
    library, collection, config, ledger = setup(tmp_path, cap=0.25)
    results = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        workers=2,
    )
    assert sorted(r.ok for r in results) == [False, True]


def test_rerun_pending_never_touches_approved_items(tmp_path):
    from fraug.batch import rerun_pending

    library, collection, config, ledger = setup(tmp_path)
    batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
    )
    approved, waiting = library.list_memes()
    library.approve(approved, 1, 2, tmp_path / "collection")
    before = sorted(p.name for p in library.meme_dir(approved).rglob("*"))
    results = rerun_pending(
        library=library,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        now=datetime(2026, 11, 25),
        workers=2,
    )
    assert [r.ok for r in results] == [True]
    assert library.runs(waiting) == [1, 2]
    assert library.runs(approved) == [1]
    assert sorted(p.name for p in library.meme_dir(approved).rglob("*")) == before
    assert library.meta(approved)["approved"] == {"run": 1, "try": 2}


def test_prefetch_caches_slowly_and_cached_only_batches_skip_the_rest(tmp_path):
    from fraug.batch import prefetch

    library, collection, config, ledger = setup(tmp_path)
    pauses = []
    assert (
        prefetch(
            1, library=library, collection=collection, sleep=pauses.append, report=lambda line: None
        )
        == 1
    )
    assert pauses == [4.0]
    cached = [a for a in collection.index() if collection.is_cached(a)]
    assert len(cached) == 1
    results = batch_skins(
        5,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        cached_only=True,
    )
    assert [r.fingerprint for r in results] == [cached[0].fingerprint]


def test_pilot_focus_prefers_assets_with_trouble_traits(tmp_path):
    from test_nft import FP_23, FP_26

    library, collection, config, ledger = setup(tmp_path)
    traits_of = {FP_23: ["Rat"], FP_26: ["Snorkel"]}
    results = batch_skins(
        1,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
        focus=(traits_of, {"Snorkel"}, 1.0),
    )
    assert [r.fingerprint for r in results] == [FP_26]


def test_an_nft_whose_run_failed_is_tried_again_next_batch(tmp_path):
    library, collection, config, ledger = setup(tmp_path)

    def broken(images, prompt, num_images, shape="auto"):
        raise RuntimeError("fal balance is empty")

    first = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=broken,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
    )
    assert not any(r.ok for r in first)
    second = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
    )
    assert sum(r.ok for r in second) == 2


def test_batch_skips_nfts_already_in_the_shared_gallery(tmp_path):
    library, collection, config, ledger = setup(tmp_path)
    results = batch_skins(
        2,
        library=library,
        collection=collection,
        config=config,
        ledger=ledger,
        call_model=fake_model,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        skip={FP_23},
    )
    assert [r.fingerprint for r in results] == [FP_26]
