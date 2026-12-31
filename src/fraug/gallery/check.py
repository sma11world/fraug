"""What CI checks on every pull request. Free and offline."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from fraug.gallery.image import SIZE
from fraug.sources.cardano import _valid_fingerprint

MAX_BYTES = 600_000
PICK_KEYS = {"item", "run", "try"}


def check(
    gallery_dir: Path, picks_file: Path, fingerprints_file: Path, *, label: str = ""
) -> list[str]:
    """Every problem with one collection's gallery, in plain words; empty means it's good."""
    gallery_dir, picks_file = Path(gallery_dir), Path(picks_file)
    files = [
        p
        for p in (sorted(gallery_dir.iterdir()) if gallery_dir.is_dir() else [])
        if not p.name.startswith(".")
    ]
    picks = json.loads(picks_file.read_text()) if picks_file.is_file() else {}
    if not files and not picks:
        return []
    if not Path(fingerprints_file).is_file():
        return [f"{label}{Path(fingerprints_file).name}: missing (run `make fingerprints`)"]
    known = set(Path(fingerprints_file).read_text().split())
    picks_name = f"{label}picks/{picks_file.name}"
    problems = []
    pictures = {p.stem for p in files if p.suffix == ".webp"}
    problems += [f"{label}{fp}.webp: in {picks_name} but missing" for fp in picks.keys() - pictures]
    for path in files:
        name = label + path.name
        fp = path.stem
        if not _valid_fingerprint(fp):
            problems.append(f"{name}: not a valid asset1 fingerprint")
            continue
        if fp not in known:
            problems.append(f"{name}: not a fingerprint in the collection")
            continue
        if path.suffix != ".webp":
            problems.append(f"{name}: must be .webp (run `make gallery`)")
            continue
        if path.is_symlink() or not path.is_file():
            problems.append(f"{name}: must be a file, not a link")
            continue
        try:
            with Image.open(path) as im:
                if im.format != "WEBP":
                    problems.append(f"{name}: not a WebP image")
                if im.size != (SIZE, SIZE):
                    problems.append(f"{name}: must be {SIZE}x{SIZE}, is {im.size[0]}x{im.size[1]}")
                if getattr(im, "n_frames", 1) != 1:
                    problems.append(f"{name}: must be one still image, not an animation")
                if "exif" in im.info or "xmp" in im.info:
                    problems.append(f"{name}: holds EXIF or XMP data; save it without")
        except OSError:
            problems.append(f"{name}: can't be opened as an image")
            continue
        if path.stat().st_size > MAX_BYTES:
            problems.append(f"{name}: over {MAX_BYTES // 1000} KB")
        entry = picks.get(fp)
        if entry is None:
            problems.append(f"{name}: no entry in {picks_name}")
        elif set(entry) != PICK_KEYS:
            problems.append(f"{name}: picks entry must hold only item, run and try")
    return sorted(problems)


def check_all(root: Path) -> list[str]:
    """character/ itself, every collection's gallery, and nothing left in the old folders."""
    from fraug.sources.registry import StepError, load_all

    try:
        entries = load_all(root)
    except StepError as error:
        return [f"character/: {error}"]
    problems = []
    for entry in entries:
        gallery = entry.gallery(root)
        problems += gallery.check(label=f"{entry.slug}/")
        problems += _strangers(gallery.folder / "traits.json", gallery.fingerprints_file)
    for folder in sorted((Path(root) / "character" / "collections").glob("*/")):
        if folder.name not in {entry.slug for entry in entries}:
            problems.append(f"character/collections/{folder.name}/: has no collection.toml")
    for old in ("gallery", "picks"):  # where V1 kept them: nothing reads these any more
        if (Path(root) / old).exists():
            problems.append(f"{old}/: goes in character/collections/<slug>/{old}/ now")
    return problems


def _strangers(traits: Path, fingerprints_file: Path) -> list[str]:
    """Hand-written traits for pfps that aren't in the collection."""
    if not (traits.is_file() and fingerprints_file.is_file()):
        return []
    known = set(fingerprints_file.read_text().split())
    return [
        f"{traits.parent.name}/{traits.name}: {fp}: not a fingerprint in the collection"
        for fp in json.loads(traits.read_text())
        if fp not in known
    ]


# --- nothing is lost --------------------------------------------------------------------------

_SKIN = re.compile(
    r"(?:gallery/(?:(?P<old>[0-9a-f]{8})/)?|character/collections/(?P<slug>[0-9a-f]{8})/gallery/)"
    r"(?P<fingerprint>asset1[a-z0-9]+)\.webp"
)


@dataclass(frozen=True)
class Skin:
    path: str
    blob: str  # git's hash of the picture's bytes


def _git(root: Path, *args: str) -> str | None:
    """What git prints, or None if it says no."""
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def _skins(listing: str, default: str) -> dict[tuple[str, str], Skin]:
    """(collection, fingerprint) -> its picture, from `git ls-tree -z` or `git ls-files -s -z`.
    V1 kept the default collection's at the top of gallery/; that's only read from old commits."""
    found = {}
    for line in filter(None, listing.split("\0")):
        facts, path = line.split("\t", 1)
        match = _SKIN.fullmatch(path)
        if match:
            blob = facts.split()[2 if " blob " in facts else 1]
            slug = match["slug"] or match["old"] or default
            found[slug, match["fingerprint"]] = Skin(path, blob)
    return found


def lost_and_changed(root: Path, against: str) -> tuple[list[Skin], list[Skin]]:
    """(SKINs in `against` that are gone now, SKINs whose picture is different now).

    Compares the two sets of SKINs, wherever their folders are, so a move is fine and a rename
    onto another pfp is a loss. `against` is taken where this branch left it; with no shared
    history, as it is. "Now" is what git has staged, which is the commit itself in CI."""
    from fraug.sources.registry import load_all

    commit = _git(root, "rev-parse", "--verify", "--quiet", f"{against}^{{commit}}")
    if commit is None:
        raise ValueError(f"git has no {against!r} to compare with. Fetch it first.")
    base = _git(root, "merge-base", commit.strip(), "HEAD") or commit
    before = _git(root, "ls-tree", "-r", "-z", base.strip())
    after = _git(root, "ls-files", "-s", "-z")
    if before is None or after is None:
        raise ValueError("git couldn't list the files to compare.")
    default = next(e.slug for e in load_all(root) if e.default)
    old, new = _skins(before, default), _skins(after, default)
    lost = [skin for key, skin in sorted(old.items()) if key not in new]
    changed = [new[k] for k, skin in sorted(old.items()) if k in new and new[k].blob != skin.blob]
    return lost, changed
