"""Adding a collection: every step of `make add-collection`, without a terminal or the network."""

import json
from datetime import date

import pytest
from conftest import png_bytes
from test_nft import FP_23, FakeChain
from test_server import FakeModel

from fraug import registry
from fraug.gallery import check_all, to_webp
from fraug.generate import Config
from fraug.nft import POLICY_ID, Collection, fingerprint
from fraug.registry import Entry, StepError, read_policy
from fraug.server import App
from fraug.settings import init as settings_init

NEW = "cd" * 28  # another policy
NAMES = ["4669673031", "4669673032", "4669673033"]
LEGACY = Entry(POLICY_ID, POLICY_ID[:8], 2, "2026-12-09", legacy_paths=True)


class FakeKoios:
    def __init__(self, rows=None, fail=None):
        self.rows = (
            [{"asset_name": n, "fingerprint": fingerprint(NEW, n)} for n in NAMES]
            if rows is None
            else rows
        )
        self.fail = fail
        self.calls = 0

    def get_json(self, url, params=None, json_body=None):
        self.calls += 1
        if self.fail:
            raise self.fail
        assert url.endswith("/policy_asset_list") and params["_asset_policy"] == NEW
        return self.rows if int(params["offset"]) == 0 else []


@pytest.fixture
def root(tmp_path):
    (tmp_path / "collections").mkdir()
    (tmp_path / "collections" / "e97a1fdf.json").write_text(json.dumps({**LEGACY.__dict__}))
    yield tmp_path
    registry.registered_policies.cache_clear()


def run(root, answers=(), koios=None, **kwargs):
    said, asked = [], list(answers)
    code = registry.wizard(
        root,
        ask=lambda prompt: asked.pop(0),
        say=said.append,
        get_json=(koios or FakeKoios()).get_json,
        today=date(2026, 12, 11),
        retry_waits=(),
        **kwargs,
    )
    return code, "\n".join(said), asked


def written(root):
    return (root / "collections" / f"{NEW[:8]}.json").exists()


# --- step 1: the policy ID -----------------------------------------------------------------


@pytest.mark.parametrize("text", [NEW, f"  {NEW.upper()} ", f"0x{NEW}"])
def test_a_policy_id_is_read_in_any_spelling(text):
    assert read_policy(text) == (NEW, False)


def test_an_asset_unit_gives_its_policy_but_asks_first():
    assert read_policy(NEW + NAMES[0]) == (NEW, True)


@pytest.mark.parametrize(
    "text, words",
    [
        ("", "56 hex characters"),
        (FP_23, "fingerprint"),
        ("cd" * 27 + "zz", "'z'"),
        ("cd" * 20, "this is 40"),
        (NEW + "a", "this is 57"),
    ],
)
def test_each_bad_policy_says_what_is_wrong(text, words):
    with pytest.raises(StepError, match=words):
        read_policy(text)


# --- the whole flow ------------------------------------------------------------------------


def test_adding_a_collection_writes_its_files_and_makes_it_active(root):
    code, said, left = run(root, ["not hex!", NEW, "y", ""])
    assert code == 0 and not left
    assert "hex only" in said and "Assets:  3" in said and "Next:" in said
    entry = json.loads((root / "collections" / "cdcdcdcd.json").read_text())
    assert entry == {
        "policy": NEW,
        "slug": "cdcdcdcd",
        "assets": 3,
        "added": "2026-12-11",
        "legacy_paths": False,
    }
    fps = (root / "picks" / "cdcdcdcd" / "fingerprints.txt").read_text().split()
    assert fps == sorted(fingerprint(NEW, n) for n in NAMES)
    assert json.loads((root / "picks" / "cdcdcdcd" / "approved.json").read_text()) == {}
    assert (root / "data" / "nft" / "cdcdcdcd" / "index.json").exists()
    assert registry.active(root).slug == "cdcdcdcd"
    assert NEW in registry.registered_policies(root)
    assert not list(root.rglob("*.tmp"))


def test_a_pasted_unit_is_confirmed_before_use(root):
    code, said, _ = run(root, [NEW + NAMES[0], "y", "y", "n"])
    assert code == 0 and "That's an asset ID" not in said  # the question was asked, not said
    assert written(root) and registry.active(root).slug == "e97a1fdf"


def test_three_bad_answers_stop_with_nothing_written(root):
    code, said, _ = run(root, ["x", "y", FP_23])
    assert code == 2 and "Stopped" in said and not written(root)


def test_saying_no_at_the_summary_writes_nothing(root):
    koios = FakeKoios()
    code, said, _ = run(root, [NEW, ""], koios=koios)  # Enter = the default, No
    assert code == 1 and "Nothing written" in said and not written(root) and koios.calls == 1
    assert not (root / "picks").exists()


def test_an_added_collection_is_not_added_twice(root):
    run(root, [NEW, "y", "n"])
    koios = FakeKoios()
    code, said, _ = run(root, [NEW, "y"], koios=koios)
    assert code == 0 and "already added" in said and koios.calls == 0
    assert registry.active(root).slug == "cdcdcdcd"


def test_two_policies_with_the_same_slug_stop(root):
    run(root, [NEW, "y", "n"])
    twin = NEW[:8] + "ef" * 24
    code, said, _ = run(root, [twin])
    assert code == 2 and "settle this by hand" in said


@pytest.mark.parametrize(
    "koios, words",
    [
        (FakeKoios(rows=[]), "no assets"),
        (FakeKoios(fail=RuntimeError("503 Service Unavailable")), "Couldn't reach Koios"),
        (
            FakeKoios(rows=[{"asset_name": NAMES[0], "fingerprint": FP_23}]),
            "doesn't match",
        ),
    ],
)
def test_the_chain_check_stops_on_anything_odd(root, koios, words):
    code, said, _ = run(root, [NEW], koios=koios)
    assert code == 2 and words in said and not written(root)


def test_too_many_assets_stop(root, monkeypatch):
    monkeypatch.setattr(registry, "MAX_ASSETS", 2)
    code, said, _ = run(root, [NEW])
    assert code == 2 and "more than 2 assets" in said and not written(root)


def test_scripted_needs_yes_and_never_switches_without_activate(root):
    code, said, _ = run(root, policy_arg=NEW)
    assert code == 2 and "YES=1" in said and not written(root)
    code, _, _ = run(root, policy_arg=NEW, yes=True)
    assert code == 0 and written(root) and registry.active(root).slug == "e97a1fdf"
    code, _, _ = run(root, policy_arg=NEW, activate=True)
    assert code == 0 and registry.active(root).slug == "cdcdcdcd"


def test_scripted_refuses_a_unit(root):
    code, said, _ = run(root, policy_arg=NEW + NAMES[0], yes=True)
    assert code == 2 and "pass its policy" in said and not written(root)


# --- the registry and active collection ---------------------------------------------------


def test_the_first_collection_is_active_until_another_is_chosen(root):
    assert registry.active(root).legacy_paths
    (root / "data").mkdir()
    (root / "data" / "settings.json").write_text(json.dumps({"collection": "deadbeef"}))
    with pytest.raises(StepError, match="isn't in collections"):
        registry.active(root)
    with pytest.raises(StepError, match="No collection"):
        registry.set_active(root, "deadbeef")


def test_a_hand_edited_registry_file_is_refused(root):
    bad = {**LEGACY.__dict__, "slug": "cdcdcdcd", "policy": NEW, "legacy_paths": False}
    (root / "collections" / "deadbeef.json").write_text(json.dumps(bad))
    with pytest.raises(StepError, match="file name must be the slug"):
        registry.load_all(root)
    assert check_all(root)[0].startswith("collections/")


def test_make_init_keeps_the_active_collection(root):
    run(root, [NEW, "y", "y"])
    settings_init(root, cap=20, workers=2)
    assert registry.active(root).slug == "cdcdcdcd"


# --- the gallery and approving ---------------------------------------------------------------


def test_each_collection_has_its_own_gallery_checked(root):
    run(root, [NEW, "y", "n"])
    (root / "gallery").mkdir()
    (root / "picks" / "approved.json").write_text("{}")
    (root / "picks" / "fingerprints.txt").write_text(f"{FP_23}\n")
    good = fingerprint(NEW, NAMES[0])
    to_webp(png_bytes(), root / "gallery" / "cdcdcdcd" / f"{good}.webp")
    (root / "picks" / "cdcdcdcd" / "approved.json").write_text(
        json.dumps({good: {"item": "x", "run": 1, "try": 1}})
    )
    assert check_all(root) == []
    to_webp(png_bytes(), root / "gallery" / "cdcdcdcd" / f"{FP_23}.webp")  # wrong collection
    to_webp(png_bytes(), root / "gallery" / "0badf00d" / f"{good}.webp")  # no such collection
    problems = check_all(root)
    assert f"cdcdcdcd/{FP_23}.webp: not a fingerprint in the collection" in problems
    assert "gallery/0badf00d/: no collection 0badf00d in collections/" in problems


def test_approving_a_new_collections_skin_goes_to_its_own_folders(root):
    run(root, [NEW, "y", "y"])
    ref = root / "refs" / "fraug.png"
    ref.parent.mkdir()
    ref.write_bytes(png_bytes())
    entries = registry.load_all(root)
    app = App(
        library_root=root / "library",
        ledger=root / "data" / "ledger.jsonl",
        config=Config("fake/model", 0.04, 1, 20.0, [ref]),
        call_model=FakeModel(),
        collection=Collection(
            root / "skin",
            policy=NEW,
            get_json=FakeChain().get_json,
            get_bytes=FakeChain().get_bytes,
        ),
        entries=entries,
    )
    fp = fingerprint(NEW, NAMES[0])
    item = app.library.add_nft(
        png_bytes(), fingerprint=fp, unit=NEW + NAMES[0], traits=[], today=date(2026, 12, 11)
    )
    app.fraugify(item, "")
    app.approve(item, 1, 1)
    assert (root / "gallery" / "cdcdcdcd" / f"{fp}.webp").exists()
    assert (root / "collection" / "skins" / "cdcdcdcd" / f"{fp}.png").exists()
    picks = json.loads((root / "picks" / "cdcdcdcd" / "approved.json").read_text())
    assert picks == {fp: {"item": item, "run": 1, "try": 1}}
    assert json.loads((root / "picks" / "approved.json").read_text()) == {}
    assert not list((root / "gallery").glob("*.webp"))
