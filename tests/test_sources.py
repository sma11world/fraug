"""Where a figure comes from: Cardano asset IDs and lookups, the
character's collections and `make add-collection`, and the Subject every figure becomes.
All offline: the chain is faked (tests/fake_chain.py)."""

import json
import random
import shutil
from datetime import date

import pytest
from conftest import FIRST_POLICY, MASCOT, ROBOT, add_nft, copy_character, png_bytes
from fake_chain import (
    FP_23,
    FP_26,
    NAME_23,
    NAME_26,
    OTHER_ENTRY,
    OTHER_NAME,
    OTHER_POLICY,
    FakeChain,
)
from test_server import FakeModel

from fraug.character import Source, check_character, load_character
from fraug.engine import Config
from fraug.engine.settings import init as settings_init
from fraug.gallery import check_all, to_webp
from fraug.sources import (
    Subject,
    active_collection,
    kind_of,
    nft,
    of_asset,
    random_nft,
    registry,
    rules_for,
    upload,
)
from fraug.sources.cardano import Collection, fingerprint, parse_asset_id
from fraug.sources.registry import StepError, read_policy
from fraug.surfaces.page import App

# === cardano: asset IDs, the index, downloads ===================================================


def test_fingerprint_matches_the_chain():
    assert fingerprint(FIRST_POLICY, NAME_23) == FP_23
    assert fingerprint(FIRST_POLICY, NAME_26) == FP_26


@pytest.mark.parametrize(
    "text, expected",
    [
        (FP_23, ("fingerprint", FP_23)),
        (f"  {FP_23.upper()} ", ("fingerprint", FP_23)),
        (FIRST_POLICY + NAME_23, ("name", NAME_23)),
        (NAME_23, ("name", NAME_23)),
        (NAME_23.upper(), ("name", NAME_23)),
    ],
)
def test_accepted_id_forms(text, expected):
    assert parse_asset_id(text, FIRST_POLICY) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Figure #02690",
        "asset1notreal",
        "abc",  # odd length
        "zz" * 4,
        "ab" * 61,  # asset names are at most 32 bytes
    ],
)
def test_bad_ids_are_refused_in_plain_words(text):
    with pytest.raises(ValueError, match="asset"):
        parse_asset_id(text, FIRST_POLICY)


@pytest.fixture
def chain():
    return FakeChain()


@pytest.fixture
def collection(tmp_path, chain):
    return Collection(
        tmp_path / "skin", policy=FIRST_POLICY, get_json=chain.get_json, get_bytes=chain.get_bytes
    )


def test_every_id_form_resolves_to_the_same_asset(collection):
    a = collection.resolve(FP_23)
    b = collection.resolve(FIRST_POLICY + NAME_23)
    c = collection.resolve(NAME_23)
    assert a == b == c
    assert a.fingerprint == FP_23
    assert a.unit == FIRST_POLICY + NAME_23


def test_unknown_asset_in_the_policy_is_refused(collection):
    with pytest.raises(ValueError, match="isn't in the collection"):
        collection.resolve("546f795f3939393939")
    with pytest.raises(ValueError, match="isn't in the collection"):
        collection.resolve("2690")  # a readable number is valid hex, but no such asset


def test_index_is_fetched_once_and_cached(collection, chain, tmp_path):
    collection.resolve(FP_23)
    collection.resolve(FP_26)
    again = Collection(
        tmp_path / "skin", policy=FIRST_POLICY, get_json=chain.get_json, get_bytes=chain.get_bytes
    )
    again.resolve(FP_23)
    assert sum(u.endswith("/policy_asset_list") for u in chain.json_calls) == 1


def test_fetch_gives_image_and_traits_and_caches_them(collection, chain):
    asset = collection.resolve(FP_23)
    image, traits = collection.fetch(asset)
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert traits == ["Antenna", "Purple Background", "Open Eyes"]
    collection.fetch(asset)
    assert len(chain.byte_calls) == 1
    assert sum(u.endswith("/asset_info") for u in chain.json_calls) == 1


def _datum(value):
    if isinstance(value, dict):
        return {"map": [{"k": _datum(k), "v": _datum(v)} for k, v in value.items()]}
    if isinstance(value, list):
        return {"list": [_datum(v) for v in value]}
    return {"int": value} if isinstance(value, int) else {"bytes": value.encode().hex()}


class Cip68Chain:
    """A collection whose metadata is in CIP-68 datums, with its helper tokens."""

    NFT = "000de140" + NAME_23  # label 222: the NFT people hold
    HELPERS = ("000643b0" + NAME_23, "001f4d70" + "526f79616c7479")  # 100 and 500
    metadata = {
        "name": "Figure #00023",
        "traits": ["Chestplate", "Belt"],
        "image": "ipfs://QmFakeCid",
    }

    def get_json(self, url, params=None, json_body=None):
        if url.endswith("/policy_asset_list"):
            names = (self.NFT, *self.HELPERS, NAME_26)
            return [{"asset_name": n, "fingerprint": fingerprint(OTHER_POLICY, n)} for n in names]
        datum = {"constructor": 0, "fields": [_datum(self.metadata), {"int": 1}]}
        return [{"minting_tx_metadata": None, "cip68_metadata": {"222": datum}}]


def _cip68_collection(tmp_path, cip68, policy=OTHER_POLICY):
    return Collection(
        tmp_path / "cip68",
        policy=policy,
        get_json=cip68.get_json,
        get_bytes=FakeChain().get_bytes,
    )


def test_a_cip68_nft_gives_its_image_and_traits(tmp_path):
    source = _cip68_collection(tmp_path, Cip68Chain(), policy=FIRST_POLICY)
    image, traits = source.fetch(source.resolve(OTHER_POLICY + Cip68Chain.NFT))
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert traits == ["Chestplate", "Belt"]
    for path in (tmp_path / "cip68").glob("*.json"):
        assert "Figure" not in path.read_text()


def test_the_index_leaves_out_cip68_helper_tokens(tmp_path):
    source = _cip68_collection(tmp_path, Cip68Chain())
    assert {a.name_hex for a in source.index()} == {Cip68Chain.NFT, NAME_26}


def test_a_cip68_datum_without_an_image_is_refused_in_plain_words(tmp_path):
    cip68 = Cip68Chain()
    cip68.metadata = {"name": "Figure #00023"}
    source = _cip68_collection(tmp_path, cip68)
    with pytest.raises(ValueError, match="no image metadata"):
        source.fetch(source.resolve(Cip68Chain.NFT))


def test_cache_keeps_no_readable_name(collection, tmp_path):
    collection.fetch(collection.resolve(FP_23))
    for path in (tmp_path / "skin").iterdir():
        assert "Figure" not in path.name
        if path.suffix == ".json" and path.name != "index.json":
            assert "Figure #" not in path.read_text()
            assert json.loads(path.read_text())["traits"]


def test_random_picks_from_the_collection(collection):
    picks = {collection.random(random.Random(seed)).fingerprint for seed in range(20)}
    assert picks == {FP_23, FP_26}


def test_index_asks_for_a_fixed_order_and_drops_duplicates(tmp_path):
    asked = []

    def get_json(url, params=None, json_body=None):
        asked.append(params)
        rows = [{"asset_name": NAME_23, "fingerprint": FP_23}] * 2
        return rows + [{"asset_name": NAME_26, "fingerprint": FP_26}]

    collection = Collection(
        tmp_path / "o", policy=FIRST_POLICY, get_json=get_json, get_bytes=lambda url: b""
    )
    assert [a.fingerprint for a in collection.index()] == [FP_23, FP_26]
    assert asked[0]["order"] == "asset_name.asc"


def test_a_cached_index_with_duplicates_is_fetched_again(tmp_path):
    folder = tmp_path / "o"
    folder.mkdir()
    dup = {"fingerprint": FP_23, "name_hex": NAME_23}
    (folder / "index.json").write_text(json.dumps([dup, dup]))
    chain = FakeChain()
    collection = Collection(
        folder, policy=FIRST_POLICY, get_json=chain.get_json, get_bytes=chain.get_bytes
    )
    assert len(collection.index()) == 2
    assert len(json.loads((folder / "index.json").read_text())) == 2


def test_rate_limited_downloads_wait_and_retry(tmp_path):
    chain = FakeChain()
    failures = {"json": 1, "bytes": 7}
    waits = []

    def flaky_json(url, params=None, json_body=None):
        if url.endswith("/asset_info") and failures["json"]:
            failures["json"] -= 1
            raise RuntimeError("Client error '429 Too Many Requests'")
        return chain.get_json(url, params=params, json_body=json_body)

    def flaky_bytes(url):
        if failures["bytes"]:
            failures["bytes"] -= 1
            raise RuntimeError("Client error '429 Too Many Requests'")
        return chain.get_bytes(url)

    collection = Collection(
        tmp_path / "o",
        policy=FIRST_POLICY,
        get_json=flaky_json,
        get_bytes=flaky_bytes,
        retry_waits=(1, 2),
        sleep=waits.append,
    )
    image, traits = collection.fetch(collection.resolve(FP_23))
    assert image[:4] == b"\x89PNG" and traits
    assert waits == [1, 1]  # one wait for Koios, one round of gateway retries


def test_downloads_give_up_after_the_last_wait(tmp_path):
    chain = FakeChain()

    def always_429(url):
        raise RuntimeError("429 Too Many Requests")

    collection = Collection(
        tmp_path / "o",
        policy=FIRST_POLICY,
        get_json=chain.get_json,
        get_bytes=always_429,
        retry_waits=(1, 2),
        sleep=lambda s: None,
    )
    with pytest.raises(RuntimeError, match="Couldn't download"):
        collection.fetch(collection.resolve(FP_23))


def test_a_unit_from_another_policy_is_accepted():
    assert parse_asset_id(OTHER_POLICY + OTHER_NAME, FIRST_POLICY) == (
        "unit",
        OTHER_POLICY + OTHER_NAME,
    )


def test_an_nft_from_another_collection_resolves_without_the_index(collection, chain):
    asset = collection.resolve(OTHER_POLICY + OTHER_NAME)
    assert asset.unit == OTHER_POLICY + OTHER_NAME and asset.policy == OTHER_POLICY
    assert asset.fingerprint == fingerprint(OTHER_POLICY, OTHER_NAME)
    assert not any(url.endswith("/policy_asset_list") for url in chain.json_calls)
    image, traits = collection.fetch(asset)
    assert image and traits == ["Hat: Beanie", "Level: 3"]
    assert chain.byte_calls == [OTHER_ENTRY["image"]]  # hosted off IPFS: fetched as is


def test_collection_assets_know_they_are_in_the_collection(collection):
    from fraug.character import load_default
    from fraug.sources import collection_of

    robot = load_default()
    assert collection_of(collection.resolve(FP_23).unit, robot).slug == "abcdef01"
    assert collection_of(OTHER_POLICY + OTHER_NAME, robot) is None


# === the collections and `make add-collection`: every step, without a terminal or the network ===


NEW = "cd" * 28  # another policy
NAMES = ["4669673031", "4669673032", "4669673033"]


def test_a_fingerprint_from_elsewhere_says_how_to_name_it(collection):
    with pytest.raises(ValueError, match=r"isn't in the active collection .*<policy ID> asset1"):
        collection.resolve(fingerprint(OTHER_POLICY, OTHER_NAME))


@pytest.mark.parametrize("between", [" ", ":", "/", ".", " : "])
def test_another_policys_nft_by_policy_and_fingerprint(tmp_path, between):
    other = FakeChain(policy=OTHER_POLICY)
    source = Collection(
        tmp_path / "skin",
        policy=FIRST_POLICY,
        get_json=other.get_json,
        get_bytes=other.get_bytes,
    )
    asset = source.resolve(f"{OTHER_POLICY}{between}{fingerprint(OTHER_POLICY, NAME_26)}")
    assert (asset.policy, asset.name_hex) == (OTHER_POLICY, NAME_26)
    assert (tmp_path / OTHER_POLICY[:8] / "index.json").is_file()  # beside, not in, its own
    assert not (tmp_path / "skin" / "index.json").exists()


def test_the_active_policy_before_a_fingerprint_is_just_the_fingerprint(collection):
    assert collection.resolve(f"{FIRST_POLICY} {FP_23}").fingerprint == FP_23


def test_a_fingerprint_not_in_the_named_policy_is_refused(tmp_path):
    other = FakeChain(policy=OTHER_POLICY)
    source = Collection(
        tmp_path / "skin", policy=FIRST_POLICY, get_json=other.get_json, get_bytes=other.get_bytes
    )
    with pytest.raises(ValueError, match="isn't in policy"):
        source.resolve(f"{OTHER_POLICY} {FP_23}")


def test_a_bad_fingerprint_after_a_policy_is_refused(collection):
    with pytest.raises(ValueError, match="asset"):
        collection.resolve(f"{OTHER_POLICY} asset1notreal")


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


def NEW_FOLDER(root):
    return root / "character" / "collections" / "cdcdcdcd"


@pytest.fixture
def root(tmp_path):
    """A repo whose character is the robot, with its first collection."""
    copy_character(tmp_path / "character")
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
    return (root / "character" / "collections" / NEW[:8] / "collection.toml").exists()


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
    assert check_character(root / "character") == []
    character = load_character(root / "character")
    new, first = character.collections["cdcdcdcd"], character.collections["abcdef01"]
    assert new.policy == NEW
    assert new.source == Source(chain="cardano", assets=3, added="2026-12-11")
    assert dict(new.traits) == {} and new.variants == ()  # taught for each collection
    assert new.figure == first.figure
    assert new.dropped_words == first.dropped_words
    assert new.dropped_traits == first.dropped_traits
    fps = (NEW_FOLDER(root) / "picks" / "fingerprints.txt").read_text().split()
    assert fps == sorted(fingerprint(NEW, n) for n in NAMES)
    assert json.loads((NEW_FOLDER(root) / "picks" / "approved.json").read_text()) == {}
    assert (root / "data" / "sources" / "cdcdcdcd" / "index.json").exists()
    assert registry.active(root).slug == "cdcdcdcd"
    assert NEW in registry.registered_policies(root)
    assert not list(root.rglob("*.tmp"))


def test_a_pasted_unit_is_confirmed_before_use(root):
    code, said, _ = run(root, [NEW + NAMES[0], "y", "y", "n"])
    assert code == 0 and "That's an asset ID" not in said  # the question was asked, not said
    assert written(root) and registry.active(root).slug == "abcdef01"


def test_a_failed_write_registers_nothing_and_a_rerun_redoes_it(root, monkeypatch):
    from fraug.character import CharacterError

    def broken(*args, **kwargs):
        raise CharacterError(["collections/cdcdcdcd/collection.toml: disk full"])

    monkeypatch.setattr(registry, "save_collection", broken)
    code, said, _ = run(root, policy_arg=NEW, yes=True)
    assert code == 2 and "Nothing registered" in said and "disk full" in said
    assert not written(root) and NEW not in registry.registered_policies(root)
    assert check_character(root / "character") == []  # the first collection still works
    monkeypatch.undo()
    code, _, _ = run(root, policy_arg=NEW, yes=True)
    assert code == 0 and written(root) and check_character(root / "character") == []


def test_three_bad_answers_stop_with_nothing_written(root):
    code, said, _ = run(root, ["x", "y", FP_23])
    assert code == 2 and "Stopped" in said and not written(root)


def test_saying_no_at_the_summary_writes_nothing(root):
    koios = FakeKoios()
    code, said, _ = run(root, [NEW, ""], koios=koios)  # Enter = the default, No
    assert code == 1 and "Nothing written" in said and not written(root) and koios.calls == 1
    assert not list(root.rglob("picks"))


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
    assert code == 0 and written(root) and registry.active(root).slug == "abcdef01"
    code, _, _ = run(root, policy_arg=NEW, activate=True)
    assert code == 0 and registry.active(root).slug == "cdcdcdcd"


def test_scripted_refuses_a_unit(root):
    code, said, _ = run(root, policy_arg=NEW + NAMES[0], yes=True)
    assert code == 2 and "pass its policy" in said and not written(root)


# --- the registry and active collection ---------------------------------------------------


def test_the_first_collection_is_active_until_another_is_chosen(root):
    assert registry.active(root).default
    (root / "data").mkdir()
    (root / "data" / "settings.json").write_text(json.dumps({"collection": "deadbeef"}))
    with pytest.raises(StepError, match="isn't one of the character's collections"):
        registry.active(root)
    with pytest.raises(StepError, match="No collection"):
        registry.set_active(root, "deadbeef")


def test_a_hand_edited_collection_file_is_refused(root):
    folder = root / "character" / "collections" / "deadbeef"
    folder.mkdir()
    first = (root / "character" / "collections" / "abcdef01" / "collection.toml").read_text()
    (folder / "collection.toml").write_text(first.replace(FIRST_POLICY, NEW))
    with pytest.raises(StepError, match="folder must be named cdcdcdcd"):
        registry.load_all(root)
    assert check_all(root)[0].startswith("character/")


def test_make_init_keeps_the_active_collection(root):
    run(root, [NEW, "y", "y"])
    settings_init(root, cap=20, workers=2)
    assert registry.active(root).slug == "cdcdcdcd"


# --- the gallery and approving ---------------------------------------------------------------


def test_each_collection_has_its_own_gallery_checked(root):
    run(root, [NEW, "y", "n"])
    good = fingerprint(NEW, NAMES[0])
    to_webp(png_bytes(), NEW_FOLDER(root) / "gallery" / f"{good}.webp")
    (NEW_FOLDER(root) / "picks" / "approved.json").write_text(
        json.dumps({good: {"item": "x", "run": 1, "try": 1}})
    )
    assert check_all(root) == []
    to_webp(png_bytes(), NEW_FOLDER(root) / "gallery" / f"{FP_23}.webp")  # wrong collection
    to_webp(png_bytes(), root / "gallery" / f"{good}.webp")  # where V1 kept them
    problems = check_all(root)
    assert f"cdcdcdcd/{FP_23}.webp: not a fingerprint in the collection" in problems
    assert "gallery/: goes in character/collections/<slug>/gallery/ now" in problems
    to_webp(png_bytes(), NEW_FOLDER(root).with_name("0badf00d") / "gallery" / f"{good}.webp")
    assert "character/collections/0badf00d/: has no collection.toml" in check_all(root)


def test_approving_a_new_collections_skin_goes_to_its_own_folders(root):
    run(root, [NEW, "y", "y"])
    ref = root / "refs" / "fraug.png"
    ref.parent.mkdir()
    ref.write_bytes(png_bytes())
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
        character=load_character(root / "character"),
    )
    fp = fingerprint(NEW, NAMES[0])
    item = add_nft(
        app.library,
        png_bytes(),
        fingerprint=fp,
        unit=NEW + NAMES[0],
        traits=[],
        today=date(2026, 12, 11),
    )
    app.fraugify(item, "")
    app.approve(item, 1, 1)
    assert (NEW_FOLDER(root) / "gallery" / f"{fp}.webp").exists()
    assert (root / "collection" / "skins" / "cdcdcdcd" / f"{fp}.png").exists()
    picks = json.loads((NEW_FOLDER(root) / "picks" / "approved.json").read_text())
    assert picks == {fp: {"item": item, "run": 1, "try": 1}}
    assert len(list(root.rglob("gallery/*.webp"))) == 1


# === subjects: every way a figure comes in, and whose rules it's drawn with ====================


@pytest.fixture
def character(tmp_path):
    """The robot plus a second collection (OTHER_POLICY) with a rule of its own."""
    root = tmp_path / "character"
    copy_character(root)
    first = (root / "collections" / "abcdef01" / "collection.toml").read_text()
    second = root / "collections" / OTHER_POLICY[:8]
    second.mkdir()
    head = first[: first.index("[traits]")].replace(FIRST_POLICY, OTHER_POLICY)
    (second / "collection.toml").write_text(
        head
        + '[traits]\n"Hat: Beanie" = "A knitted beanie on the head."\n\n'
        + '[source]\nchain = "cardano"\nassets = 10\nadded = "2026-12-14"\n'
    )
    return load_character(root)


@pytest.fixture
def first(tmp_path, chain):
    """The first collection's lookups (the active one)."""
    return Collection(
        tmp_path / "cache", policy=FIRST_POLICY, get_json=chain.get_json, get_bytes=chain.get_bytes
    )


@pytest.mark.parametrize("text", [FP_23, FIRST_POLICY + NAME_23, NAME_23])
def test_every_id_of_a_collection_asset_gives_the_same_subject(first, character, text):
    subject = nft(text, first, character=character)
    assert subject.kind == "collection" and subject.collection == "abcdef01"
    assert subject.fingerprint == FP_23 and subject.unit == FIRST_POLICY + NAME_23
    assert subject.traits == ("Antenna", "Purple Background", "Open Eyes")
    assert subject.image[:4] == b"\x89PNG"


def test_an_asset_of_another_of_the_characters_collections_is_its_own(first, character):
    subject = nft(OTHER_POLICY + OTHER_NAME, first, character=character)
    assert subject.kind == "collection" and subject.collection == OTHER_POLICY[:8]
    assert subject.traits == ("Hat: Beanie", "Level: 3")  # mapping metadata, key: value
    assert subject.fingerprint == fingerprint(OTHER_POLICY, OTHER_NAME)


def test_an_nft_from_a_policy_the_character_doesnt_have_is_kind_nft(first):
    plain = load_character(ROBOT)  # only the first collection
    subject = nft(OTHER_POLICY + OTHER_NAME, first, character=plain)
    assert subject.kind == "nft" and subject.collection is None
    assert subject.unit == OTHER_POLICY + OTHER_NAME


def test_a_random_pick_comes_from_the_collection(first, character):
    subject = random_nft(first, character=character, rng=random.Random(1))
    assert subject.kind == "collection" and subject.fingerprint in (FP_23, FP_26)


def test_an_upload_has_no_ids_and_no_traits():
    subject = upload(png_bytes())
    assert subject == Subject(kind="upload", image=png_bytes(), traits=())


def test_a_bad_id_is_refused_in_plain_words(first, character):
    with pytest.raises(ValueError, match="asset"):
        nft("Figure #02690", first, character=character)


def test_each_subject_is_drawn_with_its_own_collections_rules(first, character):
    own = rules_for(nft(OTHER_POLICY + OTHER_NAME, first, character=character), character)
    assert own.slug == OTHER_POLICY[:8]
    assert own.trait_rules(["Hat: Beanie", "Laser Eyes"]) == ["A knitted beanie on the head."]
    default = rules_for(nft(FP_23, first, character=character), character)
    assert default.slug == "abcdef01" and "Laser Eyes" in default.traits
    assert "Hat: Beanie" not in default.traits  # one collection's rules don't leak into another


def test_other_nfts_and_uploads_use_the_default_collections_rules(first, character):
    plain = load_character(ROBOT)
    other = nft(OTHER_POLICY + OTHER_NAME, first, character=plain)
    assert rules_for(other, plain).slug == "abcdef01"
    assert rules_for(upload(png_bytes()), character).slug == "abcdef01"


def test_rules_for_a_library_item_reads_its_unit(character):
    assert rules_for({"unit": OTHER_POLICY + OTHER_NAME}, character).slug == OTHER_POLICY[:8]
    assert rules_for({"unit": FIRST_POLICY + NAME_23}, character).slug == "abcdef01"
    assert rules_for({"source": "upload", "traits": []}, character).slug == "abcdef01"
    assert rules_for({"unit": None}, character).slug == "abcdef01"


def test_the_active_collection_is_the_default_until_you_choose(tmp_path, character):
    import json

    repo = tmp_path / "repo"
    shutil.copytree(character.root, repo / "character")
    assert active_collection(character, repo).slug == "abcdef01"
    (repo / "data").mkdir()
    (repo / "data" / "settings.json").write_text(json.dumps({"collection": OTHER_POLICY[:8]}))
    assert active_collection(load_character(repo / "character"), repo).slug == OTHER_POLICY[:8]


def test_a_skin_is_prompted_with_its_own_collections_rules(character):
    from fraug.engine import pfp_prompt

    traits = ["Hat: Beanie", "Laser Eyes"]
    second = {"kind": "skin", "unit": OTHER_POLICY + OTHER_NAME, "traits": traits}
    first = {"kind": "skin", "unit": FIRST_POLICY + NAME_23, "traits": traits}
    two = pfp_prompt(character, second, "item-2", note="", reference_count=1)
    one = pfp_prompt(character, first, "item-1", note="", reference_count=1)
    assert "A knitted beanie on the head." in two and "red lamps" not in two
    assert "red lamps" in one and "A knitted beanie" not in one
    assert kind_of(second, character) == "collection" == kind_of(first, character)


# === a character without a collection ===========================================================


@pytest.fixture
def mascots_root(tmp_path):
    shutil.copytree(MASCOT, tmp_path / "character")
    yield tmp_path
    registry.registered_policies.cache_clear()


def test_without_a_collection_only_a_full_unit_hex_is_looked_up(tmp_path, chain, mascot):
    nowhere = Collection(
        tmp_path / "c", policy="", get_json=chain.get_json, get_bytes=chain.get_bytes
    )
    subject = nft(OTHER_POLICY + OTHER_NAME, nowhere, character=mascot)
    assert (subject.kind, subject.collection) == ("nft", None)
    assert rules_for(subject, mascot) is mascot.collection
    assert kind_of({"unit": subject.unit}, mascot) == "nft"
    for text in (FP_23, NAME_23):
        with pytest.raises(ValueError, match="no pfp collection yet.*full unit hex"):
            nft(text, nowhere, character=mascot)
    with pytest.raises(ValueError, match="no pfp collection yet"):
        random_nft(nowhere, character=mascot)
    assert not any(url.endswith("/policy_asset_list") for url in chain.json_calls)


def test_the_registry_of_a_character_without_a_collection_is_empty(mascots_root):
    character = load_character(mascots_root / "character")
    assert registry.load_all(mascots_root) == []
    assert registry.make_active_collection(mascots_root).policy == ""
    assert active_collection(character, mascots_root) is character.collection
    assert "no pfp collection yet" in registry.describe(mascots_root)
    with pytest.raises(registry.NoCollection, match="fraug add-collection"):
        registry.active(mascots_root)


def test_the_first_collection_added_becomes_the_default(mascots_root):
    file = mascots_root / "character" / "character.toml"
    before = file.read_text()
    code, said, left = run(mascots_root, [NEW, "y"])  # it doesn't ask whether to make it active
    assert code == 0 and not left and "default and the active one" in said
    assert "character/character.toml" in said and "carry over" not in said
    assert check_character(mascots_root / "character") == []
    assert registry.active(mascots_root).slug == NEW[:8]
    assert file.read_text().replace(f'default_collection = "{NEW[:8]}"\n', "") == before
    second = load_character(mascots_root / "character").collection
    assert second.figure == "a character from an NFT collection"


def test_a_first_collection_that_cant_be_the_default_is_not_added(mascots_root, monkeypatch):
    def broken(*args):
        raise OSError("disk full")

    monkeypatch.setattr(registry, "set_default_collection", broken)
    code, said, _ = run(mascots_root, policy_arg=NEW, yes=True)
    assert code == 2 and "Nothing registered" in said and "disk full" in said
    assert check_character(mascots_root / "character") == [] and not written(mascots_root)


def test_a_second_collection_leaves_character_toml_alone(root):
    before = (root / "character" / "character.toml").read_bytes()
    run(root, [NEW, "y", "n"])
    assert (root / "character" / "character.toml").read_bytes() == before


# === traits written by hand (collections/<slug>/traits.json) ===


class NoTraitsChain(FakeChain):
    """A collection with an image for each pfp and no traits."""

    def get_json(self, url, params=None, json_body=None):
        rows = super().get_json(url, params, json_body)
        if url.endswith("/asset_info"):
            for entry in rows[0]["minting_tx_metadata"]["721"][self.policy].values():
                del entry["Attributes"]
        return rows


def _write_traits(root, traits):
    path = root / "collections" / FIRST_POLICY[:8] / "traits.json"
    path.write_text(json.dumps(traits))


def test_hand_written_traits_are_used_when_the_chain_has_none(tmp_path, tmp_character):
    root, _ = tmp_character
    chain = NoTraitsChain()
    source = Collection(
        tmp_path / "bare",
        policy=FIRST_POLICY,
        get_json=chain.get_json,
        get_bytes=chain.get_bytes,
    )
    asset = source.resolve(FIRST_POLICY + NAME_23)
    assert of_asset(asset, source, character=load_character(root)).traits == ()
    _write_traits(root, {FP_23: ["Top Hat", "Sword"]})
    # The picture is cached by now: the file still counts.
    assert of_asset(asset, source, character=load_character(root)).traits == ("Top Hat", "Sword")


def test_traits_on_chain_win_over_hand_written_ones(collection, tmp_character):
    root, _ = tmp_character
    _write_traits(root, {FP_23: ["Top Hat"]})
    subject = of_asset(collection.resolve(FP_23), collection, character=load_character(root))
    assert subject.traits == ("Antenna", "Purple Background", "Open Eyes")


@pytest.mark.parametrize(
    "text, problem",
    [
        ("{", "not valid JSON"),
        ("[]", "must be a table"),
        ('{"Figure 23": ["Hat"]}', "isn't an asset1… fingerprint"),
        ('{"asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p": "Hat"}', "must be a list of strings"),
        ('{"asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p": [" "]}', "has an empty trait"),
    ],
)
def test_the_checker_names_what_is_wrong_in_hand_written_traits(tmp_character, text, problem):
    root, _ = tmp_character
    path = root / "collections" / FIRST_POLICY[:8] / "traits.json"
    path.write_text(text)
    [found] = check_character(root)
    assert found.startswith(f"collections/{FIRST_POLICY[:8]}/traits.json") and problem in found


def test_hand_written_traits_must_belong_to_the_collection(root):
    run(root, [NEW, "y", "n"])
    path = NEW_FOLDER(root) / "traits.json"
    path.write_text(json.dumps({fingerprint(NEW, NAMES[0]): ["Hat"]}))
    assert check_all(root) == []
    path.write_text(json.dumps({FP_23: ["Hat"]}))
    assert check_all(root) == [
        f"cdcdcdcd/traits.json: {FP_23}: not a fingerprint in the collection"
    ]
