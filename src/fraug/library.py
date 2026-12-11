"""On-disk layout: one folder per meme holding its input, numbered runs and picked files.

library/2026-11-25-distracted-boyfriend/
  item.json       {"kind": "meme"} or {"kind": "skin", "fingerprint", "unit", "traits"}
                  or {"kind": "skin", "source": "upload", "traits": []}; review state is added
                  later: approved, aside, rejects (yours), prescreen (Claude's, see prescreen.py)
  input.png
  runs/001/{note.txt, try-1.png, ..., response.json}
  picked/
"""

import io
import json
import re
from datetime import date
from pathlib import Path

from PIL import Image, UnidentifiedImageError

ACCEPTED_FORMATS = {"PNG", "JPEG", "WEBP"}
_ID = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+$")


def slugify(name: str) -> str:
    stem = Path(name).stem.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem).strip("-")
    return slug[:40].strip("-") or "meme"


def to_png(data: bytes, accepted: set[str] | None = None) -> bytes:
    """Decode an image and re-encode it as PNG. Raises ValueError if it isn't one."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if accepted is not None and image.format not in accepted:
                raise ValueError(f"{image.format} is not accepted")
            image.load()
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGBA")
            out = io.BytesIO()
            image.save(out, format="PNG")
            return out.getvalue()
    except (UnidentifiedImageError, OSError) as error:
        raise ValueError(f"not a readable image: {error}") from error


class Library:
    def __init__(self, root: Path):
        self.root = Path(root)

    def add_meme(self, data: bytes, filename: str, *, today: date) -> str:
        """Store an uploaded meme as input.png and return its new id."""
        try:
            png = to_png(data, accepted=ACCEPTED_FORMATS)
        except ValueError as error:
            raise ValueError("That file isn't a PNG, JPEG or WebP image.") from error
        return self._add(png, f"{today.isoformat()}-{slugify(filename)}", {"kind": "meme"})

    def add_nft(
        self, data: bytes, *, fingerprint: str, unit: str, traits: list[str], today: date
    ) -> str:
        """Store an NFT image, named by its fingerprint only. Reuses an existing item."""
        for item_id in self.list_memes():
            if self.meta(item_id).get("fingerprint") == fingerprint:
                return item_id
        meta = {"kind": "skin", "fingerprint": fingerprint, "unit": unit, "traits": traits}
        return self._add(to_png(data), f"{today.isoformat()}-{fingerprint}", meta)

    def add_skin_image(self, data: bytes, filename: str, *, today: date) -> str:
        """Store any character image (an NFT from anywhere, a toy, a drawing) to make a SKIN of.

        It has no fingerprint, so it stays local: never in the shared gallery."""
        try:
            png = to_png(data, accepted=ACCEPTED_FORMATS)
        except ValueError as error:
            raise ValueError("That file isn't a PNG, JPEG or WebP image.") from error
        meta = {"kind": "skin", "source": "upload", "traits": []}
        return self._add(png, f"{today.isoformat()}-skin-{slugify(filename)}", meta)

    def _add(self, png: bytes, base: str, meta: dict) -> str:
        item_id, n = base, 1
        while (self.root / item_id).exists():
            n += 1
            item_id = f"{base}-{n}"
        folder = self.root / item_id
        folder.mkdir(parents=True)
        (folder / "item.json").write_text(json.dumps(meta))
        (folder / "input.png").write_bytes(png)
        return item_id

    def meta(self, meme_id: str) -> dict:
        path = self.meme_dir(meme_id) / "item.json"
        return json.loads(path.read_text()) if path.exists() else {"kind": "meme"}

    def meme_dir(self, meme_id: str) -> Path:
        folder = self.root / meme_id
        if not _ID.match(meme_id) or not folder.is_dir():
            raise KeyError(f"No meme called {meme_id!r}.")
        return folder

    def input_path(self, meme_id: str) -> Path:
        return self.meme_dir(meme_id) / "input.png"

    def runs_dir(self, meme_id: str) -> Path:
        return self.meme_dir(meme_id) / "runs"

    def run_dir(self, meme_id: str, run: int) -> Path:
        return self.runs_dir(meme_id) / f"{run:03d}"

    def next_run(self, meme_id: str) -> int:
        runs = self.runs_dir(meme_id)
        numbers = [int(p.name) for p in runs.iterdir() if p.name.isdigit()] if runs.exists() else []
        return max(numbers, default=0) + 1

    def list_memes(self) -> list[str]:
        """Meme ids, newest upload first."""
        if not self.root.exists():
            return []
        folders = [
            p for p in self.root.iterdir() if _ID.match(p.name) and (p / "input.png").exists()
        ]
        folders.sort(key=lambda p: ((p / "input.png").stat().st_mtime_ns, p.name), reverse=True)
        return [p.name for p in folders]

    def runs(self, meme_id: str) -> list[int]:
        runs = self.runs_dir(meme_id)
        if not runs.exists():
            return []
        return sorted(int(p.name) for p in runs.iterdir() if p.name.isdigit() and p.is_dir())

    def tries(self, meme_id: str, run: int) -> list[Path]:
        return sorted(
            self.run_dir(meme_id, run).glob("try-*.png"), key=lambda p: int(p.stem.split("-")[1])
        )

    def picked(self, meme_id: str) -> list[Path]:
        return sorted((self.meme_dir(meme_id) / "picked").glob("*.png"))

    def pick(self, meme_id: str, run: int, try_number: int) -> Path:
        """Copy one try full-size into picked/ and return the copy."""
        source = self.run_dir(meme_id, run) / f"try-{try_number}.png"
        if not source.is_file():
            raise KeyError(f"Run {run} has no try {try_number}.")
        target = self.meme_dir(meme_id) / "picked" / f"{meme_id}-{run:03d}-{try_number}.png"
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(source.read_bytes())
        return target

    def _write_meta(self, meme_id: str, meta: dict) -> None:
        path = self.meme_dir(meme_id) / "item.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(meta))
        tmp.replace(path)

    def approve(self, meme_id: str, run: int, try_number: int, collection_dir: Path) -> Path:
        """Mark one try as the approved SKIN and copy it to collection_dir/<fingerprint>.png.

        All attempts stay in the library; approving again replaces the earlier choice.
        """
        meta = self.meta(meme_id)
        current = meta.get("approved")
        if current and current != {"run": run, "try": try_number}:
            from fraug.generate import Locked

            raise Locked("This SKIN is already approved and locked; its pick can't change.")
        source = self.run_dir(meme_id, run) / f"try-{try_number}.png"
        if not source.is_file():
            raise KeyError(f"Run {run} has no try {try_number}.")
        name = meta.get("fingerprint") or meme_id
        collection_dir = Path(collection_dir)
        collection_dir.mkdir(parents=True, exist_ok=True)
        target = collection_dir / f"{name}.png"
        target.write_bytes(source.read_bytes())
        meta["approved"] = {"run": run, "try": try_number}
        meta.pop("aside", None)  # approving takes it out of the set-aside pile
        self._write_meta(meme_id, meta)
        return target

    def archive_runs(self, meme_id: str, keep: list[int]) -> Path | None:
        """Move every run except `keep` into runs-archive/<timestamp>/ (kept, but out of view).

        Also clears the approval, since the approved try may have been archived.
        """
        from datetime import datetime

        if self.meta(meme_id).get("approved"):
            from fraug.generate import Locked

            raise Locked("This SKIN is approved and locked; its runs stay where they are.")
        old = [n for n in self.runs(meme_id) if n not in keep]
        if not old:
            return None
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        archive = self.meme_dir(meme_id) / "runs-archive" / stamp
        archive.mkdir(parents=True)
        for number in old:
            self.run_dir(meme_id, number).rename(archive / f"{number:03d}")
        meta = self.meta(meme_id)
        if meta.pop("approved", None) is not None:
            self._write_meta(meme_id, meta)
        return archive

    def set_aside(self, meme_id: str, aside: bool) -> None:
        """Park an item for later hand-tuning (or bring it back). Approved items can't move."""
        meta = self.meta(meme_id)
        if meta.get("approved"):
            from fraug.generate import Locked

            raise Locked("This SKIN is approved and locked.")
        if aside:
            meta["aside"] = True
        else:
            meta.pop("aside", None)
        self._write_meta(meme_id, meta)

    def unlock(self, meme_id: str) -> None:
        """Owner-only: make an approved item editable again. The old pick is kept on record
        (previously_approved) and its collection image stays until a new pick replaces it."""
        meta = self.meta(meme_id)
        approved = meta.pop("approved", None)
        if approved is None:
            return
        meta["previously_approved"] = approved
        self._write_meta(meme_id, meta)

    def record_reject(self, meme_id: str, reasons: list[str]) -> None:
        """Remember why the newest run was rejected (feeds the rules report)."""
        meta = self.meta(meme_id)
        runs = self.runs(meme_id)
        meta.setdefault("rejects", []).append({"run": runs[-1] if runs else 0, "reasons": reasons})
        self._write_meta(meme_id, meta)
