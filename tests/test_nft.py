import json
import random

import pytest
from conftest import png_bytes

from fraug.nft import POLICY_ID, Collection, fingerprint, parse_asset_id

NAME_23 = "4f6e657369655f3030303233"
FP_23 = "asset1l53rz8mh9f7wt2jrt78kxeppgp3gh3cnrmjcrl"
NAME_26 = "4f6e657369655f3030303236"
FP_26 = "asset17dsp3unrx8ntllqa38rr3gm9xnvcmxhdqyg28k"
# Another Cardano collection, stored CIP-25 v2 style: name hex keys, traits as a mapping.
OTHER_POLICY = "ab" * 28
OTHER_NAME = "46696775726530303031"  # 10 bytes, like a real name
OTHER_ENTRY = {
    "image": "https://example.invalid/figure.png",
    "attributes": {"Hat": "Beanie", "Level": 3},
}


def test_fingerprint_matches_the_chain():
    assert fingerprint(POLICY_ID, NAME_23) == FP_23
    assert fingerprint(POLICY_ID, NAME_26) == FP_26


@pytest.mark.parametrize(
    "text, expected",
    [
        (FP_23, ("fingerprint", FP_23)),
        (f"  {FP_23.upper()} ", ("fingerprint", FP_23)),
        (POLICY_ID + NAME_23, ("name", NAME_23)),
        (NAME_23, ("name", NAME_23)),
        (NAME_23.upper(), ("name", NAME_23)),
    ],
)
def test_accepted_id_forms(text, expected):
    assert parse_asset_id(text) == expected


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
        parse_asset_id(text)


class FakeChain:
    """Stands in for Koios and IPFS; counts calls so caching can be checked."""

    def __init__(self):
        self.json_calls = []
        self.byte_calls = []

    def get_json(self, url, params=None, json_body=None):
        self.json_calls.append(url)
        if url.endswith("/policy_asset_list"):
            offset = int(params.get("offset", 0))
            rows = [
                {"asset_name": NAME_23, "fingerprint": FP_23},
                {"asset_name": NAME_26, "fingerprint": FP_26},
            ]
            return rows if offset == 0 else []
        if url.endswith("/asset_info"):
            policy, name = json_body["_asset_list"][0]
            if policy == OTHER_POLICY:
                return [{"minting_tx_metadata": {"721": {policy: {name: OTHER_ENTRY}}}}]
            ascii_name = bytes.fromhex(name).decode()
            return [
                {
                    "asset_name": name,
                    "fingerprint": fingerprint(POLICY_ID, name),
                    "minting_tx_metadata": {
                        "721": {
                            POLICY_ID: {
                                ascii_name: {
                                    "name": "Figure #00023",
                                    "image": ["ipfs://QmFake", "Cid"],
                                    "mediaType": "image/png",
                                    "Attributes": ["Rat", "Purple Background", "Open Eyes"],
                                }
                            }
                        }
                    },
                }
            ]
        raise AssertionError(url)

    def get_bytes(self, url):
        self.byte_calls.append(url)
        assert url.endswith("/QmFakeCid") or url == OTHER_ENTRY["image"]
        return png_bytes(size=(80, 80))


@pytest.fixture
def chain():
    return FakeChain()


@pytest.fixture
def collection(tmp_path, chain):
    return Collection(tmp_path / "skin", get_json=chain.get_json, get_bytes=chain.get_bytes)


def test_every_id_form_resolves_to_the_same_asset(collection):
    a = collection.resolve(FP_23)
    b = collection.resolve(POLICY_ID + NAME_23)
    c = collection.resolve(NAME_23)
    assert a == b == c
    assert a.fingerprint == FP_23
    assert a.unit == POLICY_ID + NAME_23


def test_unknown_asset_in_the_policy_is_refused(collection):
    with pytest.raises(ValueError, match="isn't in the collection"):
        collection.resolve("4f6e657369655f3939393939")
    with pytest.raises(ValueError, match="isn't in the collection"):
        collection.resolve("2690")  # a readable number is valid hex, but no such asset


def test_index_is_fetched_once_and_cached(collection, chain, tmp_path):
    collection.resolve(FP_23)
    collection.resolve(FP_26)
    again = Collection(tmp_path / "skin", get_json=chain.get_json, get_bytes=chain.get_bytes)
    again.resolve(FP_23)
    assert sum(u.endswith("/policy_asset_list") for u in chain.json_calls) == 1


def test_fetch_gives_image_and_traits_and_caches_them(collection, chain):
    asset = collection.resolve(FP_23)
    image, traits = collection.fetch(asset)
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    assert traits == ["Rat", "Purple Background", "Open Eyes"]
    collection.fetch(asset)
    assert len(chain.byte_calls) == 1
    assert sum(u.endswith("/asset_info") for u in chain.json_calls) == 1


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

    collection = Collection(tmp_path / "o", get_json=get_json, get_bytes=lambda url: b"")
    assert [a.fingerprint for a in collection.index()] == [FP_23, FP_26]
    assert asked[0]["order"] == "asset_name.asc"


def test_a_cached_index_with_duplicates_is_fetched_again(tmp_path):
    folder = tmp_path / "o"
    folder.mkdir()
    dup = {"fingerprint": FP_23, "name_hex": NAME_23}
    (folder / "index.json").write_text(json.dumps([dup, dup]))
    chain = FakeChain()
    collection = Collection(folder, get_json=chain.get_json, get_bytes=chain.get_bytes)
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
        get_json=chain.get_json,
        get_bytes=always_429,
        retry_waits=(1, 2),
        sleep=lambda s: None,
    )
    with pytest.raises(RuntimeError, match="Couldn't download"):
        collection.fetch(collection.resolve(FP_23))


def test_a_unit_from_another_policy_is_accepted():
    assert parse_asset_id(OTHER_POLICY + OTHER_NAME) == ("unit", OTHER_POLICY + OTHER_NAME)


def test_an_nft_from_another_collection_resolves_without_the_index(collection, chain):
    asset = collection.resolve(OTHER_POLICY + OTHER_NAME)
    assert asset.unit == OTHER_POLICY + OTHER_NAME and not asset.in_collection
    assert asset.fingerprint == fingerprint(OTHER_POLICY, OTHER_NAME)
    assert not any(url.endswith("/policy_asset_list") for url in chain.json_calls)
    image, traits = collection.fetch(asset)
    assert image and traits == ["Hat: Beanie", "Level: 3"]
    assert chain.byte_calls == [OTHER_ENTRY["image"]]  # hosted off IPFS: fetched as is


def test_collection_assets_know_they_are_in_the_collection(collection):
    assert collection.resolve(FP_23).in_collection
