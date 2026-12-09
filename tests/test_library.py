from datetime import date

import pytest
from conftest import png_bytes
from PIL import Image

from fraug.library import Library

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


FP = "asset1l53rz8mh9f7wt2jrt78kxeppgp3gh3cnrmjcrl"
UNIT = "e97a1fdfdac2c03b7dd3195e8781f6569755bcf8035a4a54955d210b4f6e657369655f3030303233"


def test_old_meme_folders_without_item_json_are_memes(tmp_path, meme_png):
    library = Library(tmp_path)
    meme_id = library.add_meme(meme_png, "cat.png", today=TODAY)
    (library.meme_dir(meme_id) / "item.json").unlink(missing_ok=True)
    assert library.meta(meme_id) == {"kind": "meme"}


def test_nft_item_is_named_by_fingerprint_only(tmp_path, meme_png):
    library = Library(tmp_path)
    item = library.add_nft(meme_png, fingerprint=FP, unit=UNIT, traits=["Rat"], today=TODAY)
    assert item == f"2026-11-25-{FP}"
    meta = library.meta(item)
    assert meta["kind"] == "skin"
    assert (meta["fingerprint"], meta["unit"], meta["traits"]) == (FP, UNIT, ["Rat"])


def test_same_nft_twice_reopens_the_existing_item(tmp_path, meme_png):
    library = Library(tmp_path)
    first = library.add_nft(meme_png, fingerprint=FP, unit=UNIT, traits=[], today=TODAY)
    again = library.add_nft(meme_png, fingerprint=FP, unit=UNIT, traits=[], today=date(2026, 12, 1))
    assert again == first


def test_approving_a_skin_copies_it_into_the_collection_by_fingerprint(tmp_path, meme_png):
    library = Library(tmp_path / "library")
    item = library.add_nft(meme_png, fingerprint=FP, unit=UNIT, traits=["Rat"], today=TODAY)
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
    assert library.meta(item)["traits"] == ["Rat"]  # the rest of item.json is kept
