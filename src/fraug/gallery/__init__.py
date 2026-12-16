"""The shared gallery: each collection's approved SKINs, tracked in git by fingerprint.

    image.py      PNG -> the WebP that's published
    check.py      what CI checks: the files, and that no SKIN is lost
    __main__.py   `fraug check-gallery | fingerprints`

Free and offline: no model calls, no network. It knows nothing of the library, so a caller hands
it the approved picture. Spec: spec/SPEC-gallery.md.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path

from fraug.gallery.check import check, check_all
from fraug.gallery.image import SIZE, to_webp
from fraug.sources.cardano import Asset

ROOT = Path(__file__).resolve().parents[3]

__all__ = [
    "SIZE",
    "AlreadyShared",
    "Gallery",
    "Pick",
    "check",
    "check_all",
    "to_webp",
    "write_fingerprints",
]

_WRITING = threading.Lock()


class AlreadyShared(Exception):
    """The gallery has a SKIN of this NFT that came from somewhere else."""

    def __init__(self, picture: Path | None):
        super().__init__("The gallery already has a SKIN of this NFT, made elsewhere.")
        self.picture = picture


@dataclass(frozen=True)
class Pick:
    """Which library try a shared SKIN is."""

    item: str
    run: int
    try_: int  # "try" in the file


class Gallery:
    """One collection's shared SKINs. The only place that knows where they are (check.py also
    reads V1's folders, in old commits)."""

    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.pictures = self.folder / "gallery"
        self.picks_file = self.folder / "picks" / "approved.json"
        self.fingerprints_file = self.folder / "picks" / "fingerprints.txt"

    @classmethod
    def at(cls, slug: str, root: Path) -> Gallery:
        """A collection's gallery in this repo."""
        return cls(Path(root) / "character" / "collections" / slug)

    def skins(self) -> list[str]:
        """The fingerprints that have a shared SKIN."""
        return sorted(p.stem for p in self.pictures.glob("*.webp"))

    def picture(self, fingerprint: str) -> Path | None:
        path = self.pictures / f"{fingerprint}.webp"
        return path if path.is_file() else None

    def pick(self, fingerprint: str) -> Pick | None:
        entry = self._picks().get(fingerprint)
        return Pick(entry["item"], entry["run"], entry["try"]) if entry else None

    def ask_first(self, fingerprint: str, item: str) -> None:
        """Raises AlreadyShared if the shared SKIN came from anything but this library item."""
        shared = self.pick(fingerprint)
        if shared and shared.item != item:
            raise AlreadyShared(self.picture(fingerprint))

    def publish(self, fingerprint: str, png: Path, pick: Pick, *, replace: bool = False) -> Path:
        """Share an approved PNG. The picture goes first, so a stop in between leaves a picture
        without its entry, which `check` reports and publishing again repairs."""
        with _WRITING:
            if not replace:
                self.ask_first(fingerprint, pick.item)
            out = to_webp(png, self.pictures / f"{fingerprint}.webp")
            picks = self._picks()  # only this entry changes
            picks[fingerprint] = {"item": pick.item, "run": pick.run, "try": pick.try_}
            self.picks_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.picks_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(sorted(picks.items())), indent=1) + "\n")
            os.replace(tmp, self.picks_file)
        return out

    def check(self, label: str = "") -> list[str]:
        """Every problem with its files, in plain words."""
        return check(self.pictures, self.picks_file, self.fingerprints_file, label=label)

    def _picks(self) -> dict[str, dict]:
        return json.loads(self.picks_file.read_text()) if self.picks_file.is_file() else {}


def write_fingerprints(assets: list[Asset], out: Path) -> Path:
    """Every fingerprint in the collection, one per line: hashes only, no asset names."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(f"{fp}\n" for fp in sorted({a.fingerprint for a in assets})))
    return out
