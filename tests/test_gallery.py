import json

from conftest import png_bytes
from PIL import Image
from test_nft import FP_23, FP_26, NAME_23, NAME_26

from fraug.gallery import SIZE, check, export, to_webp, write_fingerprints
from fraug.nft import Asset

PICK = {"item": "x", "run": 1, "try": 1}


def picks(tmp_path, entries):
    path = tmp_path / "picks.json"
    path.write_text(json.dumps(entries))
    return path


def known(tmp_path, *fps):
    path = tmp_path / "fingerprints.txt"
    path.write_text("".join(f"{fp}\n" for fp in fps))
    return path


def test_to_webp_makes_a_square_1024_webp(tmp_path):
    out = tmp_path / "g" / f"{FP_23}.webp"
    to_webp(png_bytes(size=(1000, 1000)), out)
    with Image.open(out) as im:
        assert im.format == "WEBP" and im.size == (SIZE, SIZE)


def test_export_converts_only_what_is_missing(tmp_path):
    src = tmp_path / "collection"
    src.mkdir()
    (src / f"{FP_23}.png").write_bytes(png_bytes())
    (src / f"{FP_26}.png").write_bytes(png_bytes())
    gallery = tmp_path / "gallery"
    assert export(src, gallery) == 2
    assert export(src, gallery) == 0
    assert sorted(p.name for p in gallery.iterdir()) == sorted([f"{FP_23}.webp", f"{FP_26}.webp"])


def test_check_passes_a_good_gallery(tmp_path):
    gallery = tmp_path / "gallery"
    to_webp(png_bytes(), gallery / f"{FP_23}.webp")
    assert check(gallery, picks(tmp_path, {FP_23: PICK}), known(tmp_path, FP_23)) == []


def test_check_names_every_problem(tmp_path):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    to_webp(png_bytes(), gallery / f"{FP_23}.webp")  # no pick entry
    to_webp(png_bytes(), gallery / "asset1notreal.webp")  # bad fingerprint
    (gallery / f"{FP_26}.png").write_bytes(png_bytes())  # wrong format and size
    Image.new("RGB", (512, 512)).save(gallery / f"{FP_26}.webp")  # wrong size
    # FP_23 is a valid fingerprint, but not one in the collection's list
    problems = "\n".join(check(gallery, picks(tmp_path, {FP_23: PICK}), known(tmp_path, FP_26)))
    assert "asset1notreal.webp: not a valid asset1 fingerprint" in problems
    assert f"{FP_26}.png: must be .webp" in problems
    assert f"{FP_26}.webp: must be {SIZE}x{SIZE}" in problems
    assert f"{FP_23}.webp: not a fingerprint in the collection" in problems
    assert f"{FP_26}.webp: no entry in picks" in problems


def test_check_refuses_picks_that_carry_the_unit_hex(tmp_path):
    # The unit hex spells out the asset's readable name, so the tracked picks never hold it.
    gallery = tmp_path / "gallery"
    to_webp(png_bytes(), gallery / f"{FP_23}.webp")
    entry = {**PICK, "unit": "ab" * 28 + NAME_23}
    problems = check(gallery, picks(tmp_path, {FP_23: entry}), known(tmp_path, FP_23))
    assert problems == [f"{FP_23}.webp: picks entry must hold only item, run and try"]


def test_fingerprint_list_holds_hashes_only(tmp_path):
    out = tmp_path / "fingerprints.txt"
    write_fingerprints([Asset(FP_26, NAME_26), Asset(FP_23, NAME_23)], out)
    assert out.read_text() == "\n".join(sorted([FP_23, FP_26])) + "\n"
    assert NAME_23 not in out.read_text()
