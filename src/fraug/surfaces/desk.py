"""The publishing desk: approve and unlock, the gallery list, thumbnails, the page's state
and the fal balance.

`gallery` takes its parts from here. Reviewing is fraug.teach.review. Errors are Studio's
(NotFound, ValueError, Locked), so nothing here knows HTTP.
"""

from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

from fraug.engine import (
    estimated_balance,
    read_spend,
    save_balance,
)
from fraug.gallery import AlreadyShared, Gallery, Pick
from fraug.surfaces.studio import (
    NotFound,
    Studio,
    matches,
)

THUMB_PX = 384


class Desk:
    def __init__(self, studio: Studio):
        self.studio = studio
        self.engine = studio.engine
        self.library = self.engine.library
        self.config = self.engine.config
        self.ledger = self.engine.ledger
        self.collection = studio.collection
        ledger = self.ledger
        self.thumbs = Path(ledger).parent / "thumbs"
        self.balance_file = Path(ledger).parent / "balance.json"
        # The repo this library belongs to, where approved SKINs go (so a test's go in its own).
        self.root = studio.root
        # SKINs of other NFTs and uploads (local only, never in the gallery).
        self.mine_out = self.root / "collection" / "mine"

    def file_url(self, path: Path) -> str:
        return "/files/" + path.relative_to(self.library.root).as_posix()

    def thumb_url(self, path: Path) -> str:
        return self.file_url(path).replace("/files/", "/thumbs/", 1)

    def state(self) -> dict:
        spend = read_spend(self.ledger, cap_usd=self.config.monthly_cap_usd, now=datetime.now())
        memes = []
        for meme_id in self.library.list_memes():
            runs = []
            for number in self.library.runs(meme_id):
                folder = self.library.run_dir(meme_id, number)
                note_file = folder / "note.txt"
                fraug_file = folder / "fraug.png"
                runs.append(
                    {
                        "run": number,
                        "fraug": self.file_url(fraug_file) if fraug_file.exists() else None,
                        "note": note_file.read_text() if note_file.exists() else "",
                        "tries": [self.file_url(p) for p in self.library.tries(meme_id, number)],
                    }
                )
            meta = self.library.meta(meme_id)
            memes.append(
                {
                    "id": meme_id,
                    "kind": meta["kind"],
                    "fingerprint": meta.get("fingerprint"),
                    "unit": meta.get("unit"),
                    "input": self.file_url(self.library.input_path(meme_id)),
                    "shared": self._shared(meta),
                    "runs": runs[::-1],  # newest run first
                    "picked": [self.file_url(p) for p in self.library.picked(meme_id)],
                }
            )
        chosen = self.studio.look()
        return {
            "balance": estimated_balance(self.balance_file, self.ledger),
            "fraug": {"url": self.file_url(chosen)} if chosen else None,
            "spend": {
                "month": spend.month,
                "spent_usd": round(spend.spent_usd, 4),
                "cap_usd": spend.cap_usd,
                "left_usd": round(spend.left_usd, 4),
            },
            "model": self.config.model,
            "tries_per_run": self.config.tries_per_run,
            "run_cost_usd": round(self.config.tries_per_run * self.config.price_per_image_usd, 4),
            "skin_run_cost_usd": round(self.config.price_per_image_usd, 4),
            "memes": memes,
            "character": self.studio.words(),
        }

    def gallery(self, q: str = "", offset: int = 0, limit: int = 60) -> dict:
        """The working collection's shared SKINs: approved here first, newest first, then the
        rest. Your own approved NFTs and uploads show too, marked local."""
        shared = Gallery.at(self.studio.slug, self.root)
        here: list[tuple[float, dict]] = []
        mine = set()
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            path = self.studio.approved_try(item_id)
            home = self.studio.gallery_for(meta)
            if meta["kind"] != "skin" or not path or (home and home.folder != shared.folder):
                continue
            fingerprint = meta.get("fingerprint")
            if home and (pick := home.pick(fingerprint)) and pick.item != item_id:
                continue  # replaced since by someone else's, listed below
            mine.add(fingerprint if home else None)
            if matches(item_id, meta, q):
                urls = {"full": self.file_url(path), "thumb": self.thumb_url(path)}
                tile = {"id": item_id, "fingerprint": fingerprint, "local": not home, **urls}
                here.append((path.stat().st_mtime, tile))
        here.sort(key=lambda pair: pair[0], reverse=True)
        tiles = [tile for _, tile in here]
        for fingerprint in shared.skins():
            if fingerprint not in mine and q in fingerprint:
                url = self.shared_url(shared.folder.name, fingerprint)
                urls = {"full": url, "thumb": url}
                tiles.append({"id": None, "fingerprint": fingerprint, "local": False, **urls})
        return {"count": len(tiles), "items": tiles[offset : offset + limit]}

    @staticmethod
    def shared_url(slug: str, fingerprint: str) -> str:
        return f"/gallery/{slug}/{fingerprint}.webp"

    def unlock(self, meme_id: str) -> dict:
        """Make an approved SKIN editable again. Its shared copy stays until another try is
        approved."""
        self._known(meme_id)
        self.library.unlock(meme_id)
        return {"ok": True}

    def approve(
        self, meme_id: str, run_number: int, try_number: int, *, replace: bool = False
    ) -> dict:
        """Lock a try as the SKIN and share it. Raises AlreadyShared, changing nothing, if the
        gallery has one made elsewhere, unless the person said to replace it."""
        self._known(meme_id)
        meta = self.library.meta(meme_id)
        fingerprint, gallery = meta.get("fingerprint"), self.studio.gallery_for(meta)
        if gallery and not replace:
            gallery.ask_first(fingerprint, meme_id)
        # Your own NFTs and uploads go to collection/mine/, never to a gallery.
        folder = self.root / "collection" / "skins" / gallery.folder.name if gallery else None
        try:
            png = self.library.approve(meme_id, run_number, try_number, folder or self.mine_out)
        except KeyError as error:
            raise NotFound(str(error.args[0])) from error
        if gallery:
            pick = Pick(meme_id, run_number, try_number)
            gallery.publish(fingerprint, png, pick, replace=replace)
        return {"saved": png.name}

    def approve_all(self, picks: list[tuple[str, int, int]]) -> list[str]:
        """Approve several (item, run, try). Returns the ones left alone because the gallery has
        a SKIN made elsewhere."""
        skipped = []
        for pick in picks:
            try:
                self.approve(*pick)
            except AlreadyShared:
                skipped.append(pick[0])
        return skipped

    def publish_approved(self) -> tuple[list[str], list[str]]:
        """Share every approved SKIN whose picture or entry is missing or out of date. Returns
        (fingerprints published, fingerprints left alone because theirs was made elsewhere)."""
        published, elsewhere = [], []
        for item in self.library.list_memes():
            meta = self.library.meta(item)
            gallery, png = self.studio.gallery_for(meta), self.studio.approved_try(item)
            if meta["kind"] != "skin" or not gallery or not png:
                continue
            fingerprint = meta["fingerprint"]
            pick = Pick(item, meta["approved"]["run"], meta["approved"]["try"])
            if gallery.pick(fingerprint) == pick and gallery.picture(fingerprint):
                continue
            try:
                gallery.publish(fingerprint, png, pick)
                published.append(fingerprint)
            except AlreadyShared:
                elsewhere.append(fingerprint)
        return published, elsewhere

    def _shared(self, meta: dict) -> str | None:
        """Where the page shows this NFT's shared SKIN, if the gallery has one."""
        picture = self.studio.shared_skin(meta)
        return self.shared_url(picture.parent.parent.name, picture.stem) if picture else None

    def thumbnail(self, url_path: str) -> bytes:
        source = self.library_file("/files/" + url_path.removeprefix("/thumbs/"))
        relative = source.relative_to(self.library.root.resolve())
        cached = (self.thumbs / relative).with_suffix(".jpg")
        if not cached.exists() or cached.stat().st_mtime < source.stat().st_mtime:
            from PIL import Image

            cached.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(source) as image:
                image = image.convert("RGB")
                image.thumbnail((THUMB_PX, THUMB_PX * 2))
                image.save(cached, "JPEG", quality=85)
        return cached.read_bytes()

    def pick(self, meme_id: str, run_number: int, try_number: int) -> dict:
        self._known(meme_id)
        try:
            path = self.library.pick(meme_id, run_number, try_number)
        except KeyError as error:
            raise NotFound(str(error.args[0])) from error
        return {"url": self.file_url(path), "filename": path.name}

    def library_file(self, url_path: str) -> Path:
        relative = unquote(url_path.removeprefix("/files/"))
        root = self.library.root.resolve()
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.suffix != ".png":
            raise NotFound("No such file.")
        return path

    def _known(self, meme_id: str) -> None:
        self.studio.known(meme_id)

    def set_balance(self, usd) -> dict:
        """The fal credit balance the owner reads off fal.ai; spend is subtracted from it."""
        try:
            usd = float(usd)
        except (TypeError, ValueError) as error:
            raise ValueError("Balance needs a number.") from error
        if not 0 <= usd < 100000:
            raise ValueError("That balance looks wrong.")
        save_balance(self.balance_file, usd=usd, now=datetime.now())
        return {"balance": estimated_balance(self.balance_file, self.ledger)}
