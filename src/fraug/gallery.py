"""The shared gallery: gallery/<asset1 fingerprint>.webp, tracked in git.

    python -m fraug.gallery export        # collection/skins/*.png -> gallery/*.webp (missing ones)
    python -m fraug.gallery check         # what CI runs on every pull request
    python -m fraug.gallery fingerprints  # data/nft/index.json -> picks/fingerprints.txt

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


def check(gallery_dir: Path, picks_file: Path, fingerprints_file: Path) -> list[str]:
    """Every problem with the gallery, in plain words; an empty list means it's good."""
    picks = json.loads(Path(picks_file).read_text())
    known = set(Path(fingerprints_file).read_text().split())
    problems = []
    for path in sorted(Path(gallery_dir).iterdir()):
        if path.name.startswith("."):
            continue
        name = path.name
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
            problems.append(f"{name}: no entry in picks/approved.json")
        elif set(entry) != PICK_KEYS:
            problems.append(f"{name}: picks entry must hold only item, run and try")
    return problems


def main(argv: list[str]) -> int:
    gallery = ROOT / "gallery"
    if argv[:1] == ["export"]:
        made = export(ROOT / "collection" / "skins", gallery)
        print(f"{made} new, {len(list(gallery.glob('*.webp')))} in gallery/")
        return 0
    if argv[:1] == ["check"]:
        problems = check(
            gallery, ROOT / "picks" / "approved.json", ROOT / "picks" / "fingerprints.txt"
        )
        for line in problems:
            print(line)
        print(f"{len(problems)} problem(s)" if problems else "gallery OK")
        return 1 if problems else 0
    if argv[:1] == ["fingerprints"]:
        from fraug.nft import make_collection

        assets = make_collection(ROOT / "data" / "nft").index()
        out = write_fingerprints(assets, ROOT / "picks" / "fingerprints.txt")
        print(f"{len(assets)} fingerprints -> {out.relative_to(ROOT)}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
