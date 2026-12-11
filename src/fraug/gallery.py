"""The shared gallery: gallery/<asset1 fingerprint>.webp, tracked in git.

Each registered collection (fraug.registry) has its own: the first one at gallery/*.webp with
picks/approved.json and picks/fingerprints.txt, later ones at gallery/<slug>/ and picks/<slug>/.

    python -m fraug.gallery export        # approved PNGs -> gallery WebPs (missing ones)
    python -m fraug.gallery check         # what CI runs on every pull request, every collection
    python -m fraug.gallery fingerprints  # the active collection's index -> its fingerprints.txt

Free and offline: no model calls, no network.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from PIL import Image

from fraug.nft import Asset, _valid_fingerprint

ROOT = Path(__file__).resolve().parents[2]
SIZE = 1024
QUALITY = 88
MAX_BYTES = 600_000
PICK_KEYS = {"item", "run", "try"}


def to_webp(source: bytes | Path, out: Path) -> Path:
    """Write a square SIZE x SIZE WebP of `source` to `out` (atomically)."""
    data = source.read_bytes() if isinstance(source, Path) else source
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        if im.size != (SIZE, SIZE):
            im = im.resize((SIZE, SIZE), Image.LANCZOS)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        im.save(tmp, format="WEBP", quality=QUALITY, method=6)
    tmp.replace(out)
    return out


def export(collection_dir: Path, gallery_dir: Path) -> int:
    """Convert every approved PNG that has no gallery copy yet. Returns how many were made."""
    made = 0
    for png in sorted(Path(collection_dir).glob("*.png")):
        out = Path(gallery_dir) / f"{png.stem}.webp"
        if not out.exists():
            to_webp(png, out)
            made += 1
    return made


def write_fingerprints(assets: list[Asset], out: Path) -> Path:
    """Every fingerprint in the collection, one per line: hashes only, no asset names."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{fp}\n" for fp in sorted({a.fingerprint for a in assets})))
    return out


def check(
    gallery_dir: Path, picks_file: Path, fingerprints_file: Path, *, label: str = ""
) -> list[str]:
    """Every problem with one collection's gallery, in plain words; empty means it's good.

    Sub-folders are other collections' galleries and are checked on their own (check_all)."""
    gallery_dir, picks_file = Path(gallery_dir), Path(picks_file)
    files = [
        p
        for p in (sorted(gallery_dir.iterdir()) if gallery_dir.is_dir() else [])
        if not p.name.startswith(".") and not p.is_dir()
    ]
    if not files:
        return []
    if not Path(fingerprints_file).is_file():
        return [f"{label}{Path(fingerprints_file).name}: missing (run `make fingerprints`)"]
    picks = json.loads(picks_file.read_text()) if picks_file.is_file() else {}
    known = set(Path(fingerprints_file).read_text().split())
    picks_name = f"picks/{label}{picks_file.name}"
    problems = []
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
        try:
            with Image.open(path) as im:
                if im.format != "WEBP":
                    problems.append(f"{name}: not a WebP image")
                if im.size != (SIZE, SIZE):
                    problems.append(f"{name}: must be {SIZE}x{SIZE}, is {im.size[0]}x{im.size[1]}")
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
    return problems


def check_all(root: Path = ROOT) -> list[str]:
    """Every collection's gallery, the registry files, and no folder without a collection."""
    from fraug.registry import StepError, load_all

    try:
        entries = load_all(root)
    except StepError as error:
        return [f"collections/: {error}"]
    problems = []
    for entry in entries:
        label = "" if entry.legacy_paths else f"{entry.slug}/"
        problems += check(
            entry.gallery_dir(root),
            entry.picks_file(root),
            entry.fingerprints_file(root),
            label=label,
        )
    slugs = {e.slug for e in entries if not e.legacy_paths}
    for top in ("gallery", "picks"):
        folder = Path(root) / top
        for sub in sorted(folder.iterdir()) if folder.is_dir() else []:
            if sub.is_dir() and not sub.name.startswith(".") and sub.name not in slugs:
                problems.append(f"{top}/{sub.name}/: no collection {sub.name} in collections/")
    return problems


def export_all(root: Path = ROOT) -> list[tuple[str, int, int]]:
    """(gallery folder, made, total) for every registered collection."""
    from fraug.registry import load_all

    out = []
    for entry in load_all(root):
        gallery = entry.gallery_dir(root)
        made = export(entry.skins_dir(root), gallery)
        out.append((str(gallery.relative_to(root)), made, len(list(gallery.glob("*.webp")))))
    return out


def main(argv: list[str]) -> int:
    if argv[:1] == ["export"]:
        for folder, made, total in export_all(ROOT):
            print(f"{made} new, {total} in {folder}/")
        return 0
    if argv[:1] == ["check"]:
        problems = check_all(ROOT)
        for line in problems:
            print(line)
        print(f"{len(problems)} problem(s)" if problems else "gallery OK")
        return 1 if problems else 0
    if argv[:1] == ["fingerprints"]:
        from fraug.registry import active, make_active_collection

        assets = make_active_collection(ROOT).index()
        out = write_fingerprints(assets, active(ROOT).fingerprints_file(ROOT))
        print(f"{len(assets)} fingerprints -> {out.relative_to(ROOT)}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
