import json
from datetime import date

import pytest
from conftest import add_nft, png_bytes
from PIL import Image

from fraug.engine.library import Library

TODAY = date(2026, 11, 25)


def test_new_meme_gets_a_dated_slug_and_a_png_input(tmp_path, meme_png):
    library = Library(tmp_path)
    meme_id = library.add_meme(meme_png, "Distracted Boyfriend!.jpg", today=TODAY)
    assert meme_id == "2026-11-25-distracted-boyfriend"
    with Image.open(library.input_path(meme_id)) as image:
        assert image.format == "PNG"


def test_jpeg_and_webp_are_accepted_and_stored_as_png(tmp_path):
    library = Library(tmp_path)
    for fmt in ("JPEG", "WEBP"):
        meme_id = library.add_meme(png_bytes(fmt=fmt), f"x.{fmt.lower()}", today=TODAY)
        assert library.input_path(meme_id).suffix == ".png"


def test_same_name_twice_gets_a_distinct_id(tmp_path, meme_png):
    library = Library(tmp_path)
    first = library.add_meme(meme_png, "cat.png", today=TODAY)
    second = library.add_meme(meme_png, "cat.png", today=TODAY)
    assert (first, second) == ("2026-11-25-cat", "2026-11-25-cat-2")


def test_unnamed_upload_still_gets_an_id(tmp_path, meme_png):
    assert Library(tmp_path).add_meme(meme_png, "!!!.png", today=TODAY) == "2026-11-25-meme"


def test_non_images_are_rejected_in_plain_words(tmp_path):
    with pytest.raises(ValueError, match="PNG, JPEG or WebP"):
        Library(tmp_path).add_meme(b"%PDF-1.4 hello", "doc.pdf", today=TODAY)
    assert not any(tmp_path.iterdir())


def test_unknown_meme_ids_and_path_tricks_are_refused(tmp_path):
    library = Library(tmp_path)
    for bad in ("../etc", "nope", "a/b", ""):
        with pytest.raises(KeyError):
            library.input_path(bad)


def test_runs_are_numbered_from_one(tmp_path, meme_png):
    library = Library(tmp_path)
    meme_id = library.add_meme(meme_png, "cat.png", today=TODAY)
    assert library.next_run(meme_id) == 1
    library.run_dir(meme_id, 1).mkdir(parents=True)
    assert library.next_run(meme_id) == 2
    assert library.run_dir(meme_id, 2).name == "002"


FP = "asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p"
UNIT = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef01546f795f3030303233"


def test_old_meme_folders_without_item_json_are_memes(tmp_path, meme_png):
    library = Library(tmp_path)
    meme_id = library.add_meme(meme_png, "cat.png", today=TODAY)
    (library.meme_dir(meme_id) / "item.json").unlink(missing_ok=True)
    assert library.meta(meme_id) == {"kind": "meme"}


def test_nft_item_is_named_by_fingerprint_only(tmp_path, meme_png):
    library = Library(tmp_path)
    item = add_nft(library, meme_png, fingerprint=FP, unit=UNIT, traits=["Antenna"], today=TODAY)
    assert item == f"2026-11-25-{FP}"
    meta = library.meta(item)
    assert meta["kind"] == "skin"
    assert (meta["fingerprint"], meta["unit"], meta["traits"]) == (FP, UNIT, ["Antenna"])


def test_same_nft_twice_reopens_the_existing_item(tmp_path, meme_png):
    library = Library(tmp_path)
    first = add_nft(library, meme_png, fingerprint=FP, unit=UNIT, traits=[], today=TODAY)
    again = add_nft(
        library, meme_png, fingerprint=FP, unit=UNIT, traits=[], today=date(2026, 12, 1)
    )
    assert again == first


def test_approving_a_skin_copies_it_into_the_collection_by_fingerprint(tmp_path, meme_png):
    library = Library(tmp_path / "library")
    item = add_nft(library, meme_png, fingerprint=FP, unit=UNIT, traits=["Antenna"], today=TODAY)
    run_dir = library.run_dir(item, 1)
    run_dir.mkdir(parents=True)
    for i in (1, 2, 3):
        (run_dir / f"try-{i}.png").write_bytes(png_bytes(color=(i * 50, 0, 0)))
    with pytest.raises(KeyError):
        library.approve(item, 1, 9, tmp_path / "collection")
    out = library.approve(item, 1, 2, tmp_path / "collection" / "skins")
    assert out == tmp_path / "collection" / "skins" / f"{FP}.png"
    assert out.read_bytes() == (run_dir / "try-2.png").read_bytes()
    assert library.meta(item)["approved"] == {"run": 1, "try": 2}
    assert library.meta(item)["traits"] == ["Antenna"]  # the rest of item.json is kept


def test_one_add_for_every_subject_writes_the_same_items_as_before(tmp_path, meme_png):
    from fraug.sources import Subject, upload

    library = Library(tmp_path)
    nft = Subject("collection", meme_png, ("Antenna", "Hat: Beanie"), fingerprint=FP, unit=UNIT)
    item = library.add_subject(nft, today=TODAY)
    assert item == f"{TODAY.isoformat()}-{FP}"
    assert json.loads((tmp_path / item / "item.json").read_text()) == {
        "kind": "skin",
        "fingerprint": FP,
        "unit": UNIT,
        "traits": ["Antenna", "Hat: Beanie"],
    }
    mine = library.add_subject(upload(meme_png), filename="My Guy.png", today=TODAY)
    assert mine == f"{TODAY.isoformat()}-skin-my-guy"
    assert json.loads((tmp_path / mine / "item.json").read_text()) == {
        "kind": "skin",
        "source": "upload",
        "traits": [],
    }
    with pytest.raises(ValueError, match="isn't a PNG, JPEG or WebP"):
        library.add_subject(upload(b"not an image"), filename="x.txt", today=TODAY)
