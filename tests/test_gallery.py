import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import FIRST_POLICY, png_bytes
from fake_chain import FP_23, FP_26, NAME_23, NAME_26
from PIL import Image

from fraug.gallery import (
    SIZE,
    AlreadyShared,
    Gallery,
    Pick,
    check,
    to_webp,
    write_fingerprints,
)
from fraug.gallery.__main__ import main
from fraug.gallery.check import lost_and_changed
from fraug.sources.cardano import Asset

ROBOT = Path(__file__).parent / "fixtures" / "characters" / "robot"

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
    write_fingerprints(
        [Asset(FP_26, NAME_26, FIRST_POLICY), Asset(FP_23, NAME_23, FIRST_POLICY)], out
    )
    assert out.read_text() == "\n".join(sorted([FP_23, FP_26])) + "\n"
    assert NAME_23 not in out.read_text()


def test_check_wants_a_picture_for_every_entry(tmp_path):
    missing = [f"{FP_23}.webp: in picks/picks.json but missing"]
    for make in (False, True):  # no gallery folder at all, then an empty one
        if make:
            (tmp_path / "gallery").mkdir()
        found = check(tmp_path / "gallery", picks(tmp_path, {FP_23: PICK}), known(tmp_path, FP_23))
        assert found == missing


def test_check_refuses_metadata_animations_and_links(tmp_path):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    entries, names = picks(tmp_path, {FP_23: PICK}), known(tmp_path, FP_23)
    path, image = gallery / f"{FP_23}.webp", Image.new("RGB", (SIZE, SIZE))
    exif = Image.Exif()
    exif[0x010E] = "where I live"
    image.save(path, exif=exif)
    assert "EXIF" in check(gallery, entries, names)[0]
    image.save(path, xmp=b"<x:xmpmeta/>")
    assert "XMP" in check(gallery, entries, names)[0]
    image.save(path, save_all=True, append_images=[Image.new("RGB", (SIZE, SIZE), "red")])
    assert "animation" in check(gallery, entries, names)[0]
    path.unlink()
    path.symlink_to(to_webp(png_bytes(), tmp_path / "elsewhere.webp"))
    assert "not a link" in check(gallery, entries, names)[0]


# === nothing is lost ===


class Repo:
    """A throwaway git repo with the robot character (collection abcdef01)."""

    def __init__(self, root):
        self.root = root
        shutil.copytree(ROBOT, root / "character")
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", *who, *args], cwd=self.root, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr

    def commit(self, **files):
        for path, data in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_bytes(data)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def compare(self, against="main"):
        lost, changed = lost_and_changed(self.root, against)
        return [s.path for s in lost], [s.path for s in changed]


OLD = "gallery"
NEW = "character/collections/abcdef01/gallery"
A, B = f"{FP_23}.webp", f"{FP_26}.webp"


@pytest.fixture
def repo(tmp_path):
    repo = Repo(tmp_path)
    repo.commit(**{f"{OLD}/{A}": b"a" * 500, f"{OLD}/{B}": b"b" * 500})
    repo.git("checkout", "-q", "-b", "pr")
    return repo


def test_moving_every_skin_to_its_collections_folder_loses_nothing(repo):
    (repo.root / NEW).parent.mkdir(parents=True, exist_ok=True)
    repo.git("mv", OLD, NEW)
    assert repo.compare() == ([], [])  # staged
    repo.git("commit", "-qm", "move")
    assert repo.compare() == ([], [])


def test_a_deleted_skin_is_lost_and_a_different_picture_is_flagged(repo):
    repo.git("rm", "-q", f"{OLD}/{A}")
    repo.commit(**{f"{OLD}/{B}": b"new"})
    assert repo.compare() == ([f"{OLD}/{A}"], [f"{OLD}/{B}"])


def test_a_rename_onto_another_nft_is_a_loss(repo):
    """What `git diff` calls a rename, and the old CI step let through."""
    repo.git("mv", "-f", f"{OLD}/{A}", f"{OLD}/{B}")
    repo.git("commit", "-qm", "x")
    assert repo.compare() == ([f"{OLD}/{A}"], [f"{OLD}/{B}"])


def test_a_skin_moved_to_another_collection_or_out_of_the_gallery_is_lost(repo):
    (repo.root / OLD / "cdcdcdcd").mkdir()
    repo.git("mv", f"{OLD}/{A}", f"{OLD}/cdcdcdcd/{A}")
    repo.git("mv", f"{OLD}/{B}", f"character/{B}")
    assert repo.compare() == (sorted([f"{OLD}/{A}", f"{OLD}/{B}"]), [])


def test_a_branch_behind_main_is_not_blamed_for_what_main_added(repo):
    repo.git("checkout", "-q", "main")
    repo.commit(**{f"{OLD}/cdcdcdcd/{A}": b"added later"})
    repo.git("checkout", "-q", "pr")
    repo.commit(note=b"x")
    assert repo.compare() == ([], [])
    repo.git("merge", "-q", "--no-edit", "main")  # what CI checks out
    assert repo.compare() == ([], [])
    repo.git("rm", "-q", f"{OLD}/cdcdcdcd/{A}")
    assert repo.compare() == ([f"{OLD}/cdcdcdcd/{A}"], [])


def test_a_new_history_is_compared_too(repo):
    repo.git("checkout", "-q", "--orphan", "v2")
    repo.git("rm", "-q", "--cached", f"{OLD}/{A}")
    repo.git("commit", "-qm", "fresh")
    assert repo.compare() == ([f"{OLD}/{A}"], [])


def test_an_unknown_version_is_an_error_never_a_pass(repo, capsys):
    with pytest.raises(ValueError, match="no 'origin/main'"):
        repo.compare("origin/main")
    assert main(["check", "--against", "origin/main"], root=repo.root) == 1
    assert "gallery OK" not in capsys.readouterr().out


def test_github_shows_the_message_on_the_file(repo, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # set when CI runs this test
    repo.git("rm", "-q", f"{OLD}/{A}")
    assert main(["check", "--against", "main"], root=repo.root) == 1
    assert f"error: {OLD}/{A}: this SKIN is gone" in capsys.readouterr().out
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    main(["check", "--against", "main"], root=repo.root)
    assert f"::error file={OLD}/{A}::this SKIN is gone" in capsys.readouterr().out


# === publishing ===

MINE, THEIRS = Pick("2026-12-15-mine", 1, 1), Pick("2026-11-26-theirs", 3, 2)


@pytest.fixture
def shared(tmp_path):
    """A collection's gallery with one SKIN in it, made elsewhere."""
    gallery = Gallery.at("abcdef01", tmp_path)
    gallery.publish(FP_23, png(tmp_path, "theirs", "blue"), THEIRS)
    write_fingerprints(
        [Asset(FP_26, NAME_26, FIRST_POLICY), Asset(FP_23, NAME_23, FIRST_POLICY)],
        gallery.fingerprints_file,
    )
    return gallery


def png(tmp_path, name, color="red"):
    path = tmp_path / f"{name}.png"
    Image.new("RGB", (64, 64), color).save(path)
    return path


def test_every_collection_has_the_same_folders(tmp_path):
    for slug in ("abcdef01", "cdcdcdcd"):
        gallery, folder = Gallery.at(slug, tmp_path), tmp_path / "character/collections" / slug
        assert gallery.pictures == folder / "gallery"
        assert gallery.picks_file == folder / "picks" / "approved.json"
        assert gallery.fingerprints_file == folder / "picks" / "fingerprints.txt"
        assert gallery.skins() == [] and gallery.check() == []


def test_publishing_adds_one_skin_and_leaves_the_rest(shared, tmp_path):
    before = shared.picture(FP_23).read_bytes()
    assert shared.publish(FP_26, png(tmp_path, "mine"), MINE) == shared.picture(FP_26)
    assert (shared.pick(FP_26), shared.pick(FP_23)) == (MINE, THEIRS)
    assert shared.picture(FP_23).read_bytes() == before
    assert shared.skins() == sorted([FP_23, FP_26]) and shared.check() == []


def test_a_skin_made_elsewhere_is_only_replaced_when_told(shared, tmp_path):
    before = shared.picture(FP_23).read_bytes()
    with pytest.raises(AlreadyShared, match="made elsewhere"):
        shared.publish(FP_23, png(tmp_path, "mine"), MINE)
    assert shared.picture(FP_23).read_bytes() == before and shared.pick(FP_23) == THEIRS
    shared.publish(FP_23, png(tmp_path, "mine"), MINE, replace=True)
    assert shared.picture(FP_23).read_bytes() != before and shared.pick(FP_23) == MINE
    shared.publish(FP_23, png(tmp_path, "again", "green"), Pick(MINE.item, 2, 1))  # now its own
    assert shared.pick(FP_23).run == 2 and shared.check() == []


def test_a_stop_before_the_entry_is_reported_and_repaired(shared, tmp_path, monkeypatch):
    def stop(*args, **kwargs):
        raise OSError("disk full")

    with monkeypatch.context() as broken, pytest.raises(OSError, match="disk full"):
        broken.setattr("fraug.gallery.json.dumps", stop)
        shared.publish(FP_26, png(tmp_path, "mine"), MINE)
    assert shared.check() == [f"{FP_26}.webp: no entry in picks/approved.json"]
    shared.publish(FP_26, png(tmp_path, "mine"), MINE)
    assert shared.check() == []


def test_publishing_from_many_threads_keeps_every_entry(tmp_path):
    gallery, picture = Gallery(tmp_path), png(tmp_path, "one")
    names = [f"asset1many{n:02d}" for n in range(24)]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda fp: gallery.publish(fp, picture, Pick(fp, 1, 1)), names))
    assert gallery.skins() == names and all(gallery.pick(fp).item == fp for fp in names)
