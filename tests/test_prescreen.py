import json
from datetime import date

import pytest
from conftest import FIRST_POLICY, add_nft, png_bytes

from fraug.engine import Library
from fraug.teach.prescreen import latest, pending, record, score


def _skin(library, n, runs=1, traits=("Laser Eyes", "Yellow Tag")):
    item = add_nft(
        library,
        png_bytes(),
        fingerprint=f"asset1fake{n}",
        unit=FIRST_POLICY + f"{n:02d}",
        traits=list(traits),
        today=date(2026, 12, 1),
    )
    for number in range(1, runs + 1):
        folder = library.run_dir(item, number)
        folder.mkdir(parents=True)
        (folder / "try-1.png").write_bytes(png_bytes())
    return item


@pytest.fixture
def library(tmp_path):
    return Library(tmp_path / "library")


def test_pending_lists_the_newest_run_with_its_rules_and_paths(library):
    item = _skin(library, 1, runs=2)
    [entry] = pending(library)
    assert entry["item"] == item and entry["run"] == 2 and entry["label"] == "asset1fake1"
    assert entry["tries"] == [str(library.run_dir(item, 2) / "try-1.png")]
    assert entry["figure"] == str(library.input_path(item))
    assert entry["traits"] == ["Laser Eyes"]  # dropped traits are never shown
    assert entry["trait_rules"] == ["Two red lamps for eyes."]


def test_pending_skips_judged_approved_and_parked_items(library, tmp_path):
    judged, approved, parked, waiting = (_skin(library, n) for n in range(4))
    record(library, judged, run=1, try_number=1, verdict="pass")
    library.approve(approved, 1, 1, tmp_path / "out")
    library.set_aside(parked, True)
    assert [e["item"] for e in pending(library)] == [waiting]


def test_a_new_run_needs_a_new_look(library):
    item = _skin(library, 1)
    record(library, item, run=1, try_number=1, verdict="redo", reasons=["rust"])
    folder = library.run_dir(item, 2)
    folder.mkdir()
    (folder / "try-1.png").write_bytes(png_bytes())
    assert [e["run"] for e in pending(library)] == [2]
    assert latest(library.meta(item), 2) is None and latest(library.meta(item), 1)


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"verdict": "maybe"}, "verdict"),
        ({"verdict": "redo"}, "reason"),
        ({"verdict": "redo", "reasons": ["vibes"]}, "unknown"),
        ({"verdict": "pass", "run": 9}, "no run 9"),
    ],
)
def test_record_refuses_what_doesnt_fit(library, kwargs, message):
    item = _skin(library, 1)
    with pytest.raises(ValueError, match=message):
        record(library, item, **{"run": 1, "try_number": 1, **kwargs})


def test_verdicts_stay_apart_from_human_rejects(library):
    item = _skin(library, 1)
    record(library, item, run=1, try_number=1, verdict="redo", reasons=["rust"], note="x" * 999)
    meta = library.meta(item)
    assert "rejects" not in meta  # make rules learns from people only
    assert meta["prescreens"][0]["reasons"] == ["rust"]
    assert len(meta["prescreens"][0]["note"]) == 300


def test_score_compares_claude_with_what_people_decided_later(library, tmp_path):
    agree_pass, too_lenient, too_strict, open_ = (_skin(library, n, runs=2) for n in range(4))
    agree_redo = _skin(library, 9, runs=1)
    for item in (agree_pass, too_strict):
        record(
            library,
            item,
            run=2,
            try_number=1,
            verdict="pass" if item == agree_pass else "redo",
            reasons=["other"],
        )
        library.approve(item, 2, 1, tmp_path / "out")
    record(library, agree_redo, run=1, try_number=1, verdict="redo", reasons=["rust"])
    library.record_reject(agree_redo, ["rust"])  # a person rejected run 1 for the same reason
    record(library, too_lenient, run=1, try_number=1, verdict="pass")
    library.approve(too_lenient, 2, 1, tmp_path / "out")  # a person redid run 1
    record(library, open_, run=2, try_number=1, verdict="pass")
    result = score(library)
    assert result["matrix"] == {"pass/pass": 1, "pass/redo": 1, "redo/pass": 1, "redo/redo": 1}
    assert result["undecided"] == 1 and result["decided"] == 4 and result["agreement"] == 0.5
    assert {m["item"] for m in result["misses"]} == {too_lenient, too_strict}


def test_backtest_hides_the_outcome_and_scores_against_it(library, tmp_path):
    from fraug.teach.prescreen import backtest_sample, record_backtest, score_backtest

    good, bad = _skin(library, 1, runs=1), _skin(library, 2, runs=2)
    library.approve(good, 1, 1, tmp_path / "out")
    library.approve(bad, 2, 1, tmp_path / "out")  # so run 1 of bad was redone
    sample = backtest_sample(library, 10)
    assert {(c["item"], c["run"]) for c in sample} == {(good, 1), (bad, 1), (bad, 2)}
    assert all("approved" not in json.dumps(c) and "reject" not in json.dumps(c) for c in sample)
    log = tmp_path / "bt.jsonl"
    record_backtest(log, good, 1, "pass", [])
    record_backtest(log, bad, 1, "pass", [])
    record_backtest(log, bad, 1, "redo", ["rust"])  # a second look replaces the first
    result = score_backtest(library, log)
    assert result["agreement"] == 1.0 and result["decided"] == 2


def test_each_skin_is_shown_with_its_own_collections_rules(library, tmp_character):
    from dataclasses import replace

    from fraug.character import save_collection

    root, load = tmp_character
    first = load(root).collection
    second = replace(
        first, slug="cdcdcdcd", policy="cd" * 28, traits={"Laser Eyes": "One big blue lamp."}
    )
    save_collection(root, second)
    for n, policy in enumerate([first.policy, second.policy]):
        item = add_nft(
            library,
            png_bytes(),
            fingerprint=f"asset1own{n}",
            unit=policy + "01",
            traits=["Laser Eyes"],
            today=date(2026, 12, 1),
        )
        library.run_dir(item, 1).mkdir(parents=True)
    cards = {c["label"]: c for c in pending(library, character=load(root))}
    assert cards["asset1own0"]["trait_rules"] == ["Two red lamps for eyes."]
    assert cards["asset1own1"]["trait_rules"] == ["One big blue lamp."]
    assert {c["source"] for c in cards.values()} == {"collection"}


def test_going_back_to_an_earlier_try_still_counts_as_passed(library, tmp_path):
    back, chips = _skin(library, 1, runs=2), _skin(library, 2, runs=2)
    library.record_reject(back, [], run=1, note="more tin")
    library.record_reject(chips, ["rust"], run=1)
    for item in (back, chips):
        record(library, item, run=1, try_number=1, verdict="pass")
        library.approve(item, 1, 1, tmp_path / "out")
    assert score(library)["matrix"] == {
        "pass/pass": 1,
        "pass/redo": 1,
        "redo/pass": 0,
        "redo/redo": 0,
    }
