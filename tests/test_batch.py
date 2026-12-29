import random
from datetime import date, datetime

import pytest
from conftest import FIRST_POLICY, add_nft, copy_character, png_bytes
from fake_chain import FP_23, FP_26, FakeChain

from fraug.character import load_default
from fraug.engine import Config, Engine, Library, ModelResult
from fraug.sources.cardano import Collection
from fraug.surfaces.batch import batch_skins


def fake_model(images, prompt, num_images, shape="auto"):
    return ModelResult(images=[png_bytes() for _ in range(num_images)])


def engine_for(library, config, ledger, model):
    return Engine(
        character=load_default(), config=config, library=library, ledger=ledger, model=model
    )


def setup(tmp_path, cap=20.0):
    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    chain = FakeChain()
    return (
        Library(tmp_path / "library"),
        Collection(
            tmp_path / "skin",
            policy=FIRST_POLICY,
            get_json=chain.get_json,
            get_bytes=chain.get_bytes,
        ),
        Config("fake/model", 0.07, 3, cap, [ref]),
        tmp_path / "ledger.jsonl",
    )


def test_batch_makes_new_random_skins_and_skips_ones_already_done(tmp_path):
    library, collection, config, ledger = setup(tmp_path)
    done = add_nft(library, png_bytes(), fingerprint=FP_23, unit="x", traits=[], today=date.today())
    library.run_dir(done, 1).mkdir(parents=True)  # it has a run, so it counts as done
    results = batch_skins(
        2,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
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
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
    )
    assert [r.ok for r in results] == [True, False]
    assert "cap" in results[1].error


def test_batch_with_workers_still_stops_at_the_cap(tmp_path):
    library, collection, config, ledger = setup(tmp_path, cap=0.25)
    results = batch_skins(
        2,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        workers=2,
    )
    assert sorted(r.ok for r in results) == [False, True]


def test_rerun_pending_never_touches_approved_items(tmp_path):
    from fraug.surfaces.batch import rerun_pending

    library, collection, config, ledger = setup(tmp_path)
    batch_skins(
        2,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
    )
    approved, waiting = library.list_memes()
    library.approve(approved, 1, 2, tmp_path / "collection")
    before = sorted(p.name for p in library.meme_dir(approved).rglob("*"))
    results = rerun_pending(
        engine=engine_for(library, config, ledger, fake_model),
        now=datetime(2026, 11, 25),
        workers=2,
    )
    assert [r.ok for r in results] == [True]
    assert library.runs(waiting) == [1, 2]
    assert library.runs(approved) == [1]
    assert sorted(p.name for p in library.meme_dir(approved).rglob("*")) == before
    assert library.meta(approved)["approved"] == {"run": 1, "try": 2}


def test_prefetch_caches_slowly_and_cached_only_batches_skip_the_rest(tmp_path):
    from fraug.surfaces.batch import prefetch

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
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        cached_only=True,
    )
    assert [r.fingerprint for r in results] == [cached[0].fingerprint]


def test_pilot_focus_prefers_assets_with_trouble_traits(tmp_path):
    from fake_chain import FP_23, FP_26

    library, collection, config, ledger = setup(tmp_path)
    traits_of = {FP_23: ["Antenna"], FP_26: ["Laser Eyes"]}
    results = batch_skins(
        1,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
        focus=(traits_of, {"Laser Eyes"}, 1.0),
    )
    assert [r.fingerprint for r in results] == [FP_26]


def test_an_nft_whose_run_failed_is_tried_again_next_batch(tmp_path):
    library, collection, config, ledger = setup(tmp_path)

    def broken(images, prompt, num_images, shape="auto"):
        raise RuntimeError("fal balance is empty")

    first = batch_skins(
        2,
        engine=engine_for(library, config, ledger, broken),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
    )
    assert not any(r.ok for r in first)
    second = batch_skins(
        2,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 30),
    )
    assert sum(r.ok for r in second) == 2


def test_batch_skips_nfts_already_in_the_shared_gallery(tmp_path):
    library, collection, config, ledger = setup(tmp_path)
    results = batch_skins(
        2,
        engine=engine_for(library, config, ledger, fake_model),
        collection=collection,
        rng=random.Random(1),
        now=datetime(2026, 11, 25),
        skip={FP_23},
    )
    assert [r.fingerprint for r in results] == [FP_26]


def test_the_pilot_reads_traits_through_the_collection(tmp_path):
    import json

    from fraug.character import load_default
    from fraug.sources.registry import active
    from fraug.surfaces.batch import _pilot_focus

    copy_character(tmp_path / "character")
    robot = load_default()
    entry = active(tmp_path)
    with pytest.raises(ValueError, match="No trait list"):
        _pilot_focus(robot, tmp_path)
    entry.cache_dir(tmp_path).mkdir(parents=True)
    (entry.cache_dir(tmp_path) / "traits-all.json").write_text(json.dumps({"asset1x": ["Antenna"]}))
    traits_of, trouble, lean = _pilot_focus(robot, tmp_path)
    assert traits_of == {"asset1x": ["Antenna"]} and lean == 0.7
    assert trouble == set(robot.collections[entry.slug].traits)
