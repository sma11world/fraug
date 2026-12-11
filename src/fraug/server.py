"""The local page: stdlib HTTP server on 127.0.0.1 with a few JSON endpoints.

    GET  /                          the page
    GET  /api/state                 spend this month + every meme, newest first
    POST /api/memes                 raw image body, X-Filename header -> {"id"}
    POST /api/balance               {"usd"} -> the fal credit balance as of now
    POST /api/nfts               {"id"} or {"random": true} -> NFT item (free lookup)
    POST /api/skins              raw image bytes -> SKIN item from any picture (stays local)
    GET  /traits, /api/traits       the trait guide and approved SKINs to pick references from
    POST /api/traits/pick           {"trait", "item"|null} -> toggle an owner reference for a trait
    POST /api/fraug                 {"url"} of a saved try, or {"reset": true} -> fraug for memes
    GET  /api/review                ?status=pending|approved&offset&limit -> SKINs to review
    POST /api/memes/<id>/approve    {"run", "try"} -> copy to collection/skins/<fingerprint>.png
    POST /api/review/bulk           {"approve", "redo", "aside": [ids]} -> grid review in one go
    POST /api/memes/<id>/aside      {"aside": bool} -> park for hand-tuning / back to review
    POST /api/review/rerun-aside    fresh try for every set-aside SKIN; each returns to review
    POST /api/memes/<id>/unlock     owner-only: make an approved SKIN editable again
    GET  /api/gallery               every approved pick (thumb + full size)
    GET  /thumbs/<id>/...           small cached JPEG of a library image
    POST /api/memes/<id>/restart    fresh plain run, then earlier runs move to runs-archive/
    POST /api/memes/<id>/runs       {"note", "prompt"?} -> one paid run (prompt: edited SKIN prompt)
    GET  /api/memes/<id>/prompt     the SKIN prompt under today's rules, and the latest run's
    POST /api/memes/<id>/pick       {"run", "try"} -> copies the try into picked/
    GET  /files/<id>/...            images from the library

Every POST needs the X-Fraug header, which a page on another site can't send without a CORS
preflight this server never answers. Requests must name 127.0.0.1 or localhost as their host,
so a DNS-rebinding page can't reach it under its own name either. Either way, no other
website can spend money through this server.
"""

import json
import mimetypes
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from fraug import prescreen
from fraug.budget import estimated_balance, read_spend, save_balance
from fraug.gallery import to_webp
from fraug.generate import CallModel, CapReached, Config, Locked, run, skin_prompt
from fraug.library import Library
from fraug.nft import Collection
from fraug.playbook import REASONS
from fraug.registry import Entry, for_unit, load_all, make_active_collection

ROOT = Path(__file__).resolve().parents[2]
HOST = "127.0.0.1"
PORT = 8765
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
_MEME_ROUTE = re.compile(r"^/api/memes/([^/]+)/(runs|pick|approve|restart|aside|unlock)$")
THUMB_PX = 384
_PROMPT_ROUTE = re.compile(r"^/api/memes/([^/]+)/prompt$")
_TRY_FILE = re.compile(r"^[^/]+/runs/\d{3}/try-\d+\.png$")


class HttpError(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


class App:
    def __init__(
        self,
        *,
        library_root: Path,
        ledger: Path,
        config: Config,
        call_model: CallModel | None = None,
        collection: Collection | None = None,
        collection_out: Path | None = None,
        gallery_out: Path | None = None,
        entries: list[Entry] | None = None,
    ):
        self.library = Library(library_root)
        self.collection = collection
        # The registered collections (fraug.registry): each approved SKIN goes to its own.
        self.entries = load_all(ROOT) if entries is None else entries
        self.chosen_file = Path(ledger).parent / "fraug.json"
        self.thumbs = Path(ledger).parent / "thumbs"
        self.balance_file = Path(ledger).parent / "balance.json"
        # Tracked in git: every approved pick, so the collection can be rebuilt from library/.
        self.picks_file = Path(library_root).parent / "picks" / "approved.json"
        # Grid rejects are redone in the background, one try each.
        self.redoing: set[str] = set()
        self._redo_lock = threading.Lock()
        self._redo_pool = ThreadPoolExecutor(max_workers=4)
        self.collection_out = collection_out or Path(library_root).parent / "collection" / "skins"
        # SKINs of other NFTs and uploads (local only, never in the gallery).
        self.mine_out = self.collection_out.parent / "mine"
        # Tracked in git: the shared WebP copy of every approved SKIN (fraug.gallery).
        self.gallery_out = gallery_out or Path(library_root).parent / "gallery"
        # Tracked in git: the per-trait guide (good / not this / the owner's reference pick).
        self.guide_file = Path(library_root).parent / "playbook" / "trait-guide.json"
        self.ledger = ledger
        self.config = config
        self._call_model = call_model
        self._model_lock = threading.Lock()

    def call_model(self) -> CallModel:
        with self._model_lock:
            if self._call_model is None:
                from fraug.fal_model import make_fal_model

                extra = {"quality": self.config.quality} if self.config.quality else None
                self._call_model = make_fal_model(self.config.model, extra_args=extra)
            return self._call_model

    def chosen_fraug(self) -> Path | None:
        """The saved try every person in a meme becomes, or None for the original fraug."""
        if not self.chosen_file.exists():
            return None
        path = self.library.root / json.loads(self.chosen_file.read_text())["file"]
        return path if path.is_file() else None

    def choose_fraug(self, url: str | None, reset: bool) -> dict:
        if reset:
            self.chosen_file.unlink(missing_ok=True)
            return {"fraug": None}
        if not url or not url.startswith("/files/"):
            raise HttpError(HTTPStatus.NOT_FOUND, "Pick one of your saved tries.")
        path = self.library_file(url)
        relative = path.relative_to(self.library.root.resolve()).as_posix()
        if not _TRY_FILE.match(relative):
            raise HttpError(HTTPStatus.NOT_FOUND, "Pick one of your saved tries.")
        self.chosen_file.parent.mkdir(parents=True, exist_ok=True)
        self.chosen_file.write_text(json.dumps({"file": relative}))
        return {"fraug": {"url": url}}

    def file_url(self, path: Path) -> str:
        return "/files/" + path.relative_to(self.library.root).as_posix()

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
                    "runs": runs[::-1],  # newest run first
                    "picked": [self.file_url(p) for p in self.library.picked(meme_id)],
                }
            )
        chosen = self.chosen_fraug()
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
        }

    @staticmethod
    def _matches(item_id: str, meta: dict, q: str) -> bool:
        """Search by any part of the fingerprint, the unit hex or the item id."""
        if not q:
            return True
        haystack = " ".join([item_id, meta.get("fingerprint") or "", meta.get("unit") or ""])
        return q in haystack.lower()

    def review(self, status: str, offset: int, limit: int, q: str = "") -> dict:
        """SKINs that have tries: pending (no approved pick yet) or approved."""
        generated, approved_count, aside_count, matching = 0, 0, 0, []
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            if meta["kind"] != "skin" or not self.library.runs(item_id):
                continue
            generated += 1
            approved = meta.get("approved")
            approved_count += bool(approved)
            aside = bool(meta.get("aside")) and not approved
            aside_count += aside
            if item_id in self.redoing:
                continue
            state = "approved" if approved else "aside" if aside else "pending"
            if state == status and self._matches(item_id, meta, q):
                matching.append((item_id, meta))
        matching.sort(key=lambda pair: pair[0])  # stable order while reviewing
        items = []
        for item_id, meta in matching[offset : offset + limit]:
            runs = []
            for number in reversed(self.library.runs(item_id)):
                tries = self.library.tries(item_id, number)
                note_file = self.library.run_dir(item_id, number) / "note.txt"
                runs.append(
                    {
                        "run": number,
                        "note": note_file.read_text() if note_file.exists() else "",
                        "tries": [self.file_url(p) for p in tries],
                        "thumbs": [
                            self.file_url(p).replace("/files/", "/thumbs/", 1) for p in tries
                        ],
                    }
                )
            items.append(
                {
                    "id": item_id,
                    "fingerprint": meta.get("fingerprint"),
                    "input": self.file_url(self.library.input_path(item_id)).replace(
                        "/files/", "/thumbs/", 1
                    ),
                    "approved": meta.get("approved"),
                    # Claude's suggestion for the run on show, if it looked (fraug.prescreen).
                    "prescreen": prescreen.latest(meta, runs[0]["run"]) if runs else None,
                    "runs": runs,
                }
            )
        total = len(self.collection.index()) if self.collection else None
        return {
            "counts": {
                "approved": approved_count,
                "aside": aside_count,
                "generated": generated,
                "total": total,
            },
            "redoing": len(self.redoing),
            "matching": len(matching),
            "items": items,
        }

    def restart(self, meme_id: str) -> dict:
        """Start over: a fresh run with no note; only if it succeeds are earlier runs archived."""
        self._known(meme_id)
        if self.library.meta(meme_id).get("approved"):
            raise HttpError(HTTPStatus.CONFLICT, "This SKIN is approved and locked.")
        result = self.fraugify(meme_id, "")
        archive = self.library.archive_runs(meme_id, keep=[result["run"]])
        return {**result, "archived": archive.name if archive else None}

    def bulk_review(
        self,
        approve_ids: list[str],
        redo_ids: list[str],
        aside_ids: list[str] = (),
        reasons: dict | None = None,
    ) -> dict:
        """Approve each item's newest try 1; redo rejects (one try); park set-aside items."""
        approved = queued = parked = 0
        for item_id in aside_ids:
            self._known(item_id)
            if self.library.meta(item_id).get("approved"):
                continue
            self.library.set_aside(item_id, True)
            parked += 1
        for item_id in approve_ids:
            self._known(item_id)
            runs = self.library.runs(item_id)
            meta = self.library.meta(item_id)
            if not runs or meta.get("approved") or meta.get("aside") or item_id in self.redoing:
                continue
            self._approve(item_id, runs[-1], 1)
            approved += 1
        if approved:
            self.write_picks()
        for item_id in redo_ids:
            self._known(item_id)
            with self._redo_lock:
                meta = self.library.meta(item_id)
                if item_id in self.redoing or meta.get("approved") or meta.get("aside"):
                    continue
                self.redoing.add(item_id)
            picked = [r for r in (reasons or {}).get(item_id, []) if r in REASONS]
            if picked:
                self.library.record_reject(item_id, picked)
            note = " ".join(REASONS[r] for r in picked if REASONS[r])
            self._redo_pool.submit(self._redo_one, item_id, False, note)
            queued += 1
        return {"approved": approved, "queued": queued, "aside": parked}

    def rerun_aside(self) -> dict:
        queued = 0
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            if meta["kind"] != "skin" or not meta.get("aside") or meta.get("approved"):
                continue
            with self._redo_lock:
                if item_id in self.redoing:
                    continue
                self.redoing.add(item_id)
            self._redo_pool.submit(self._redo_one, item_id, True)
            queued += 1
        return {"queued": queued}

    def _redo_one(self, item_id: str, unpark: bool = False, note: str = "") -> None:
        try:
            run(
                self.library,
                item_id,
                note=note,
                config=replace(self.config, tries_per_run=1),
                ledger=self.ledger,
                call_model=self.call_model(),
            )
            if unpark:  # only once the fresh try exists
                self.library.set_aside(item_id, False)
        except Exception as error:  # noqa: BLE001 - shown in the console; the item stays pending
            print(f"redo {item_id} failed: {error}", flush=True)
        finally:
            with self._redo_lock:
                self.redoing.discard(item_id)

    def gallery(self, q: str = "") -> dict:
        items = []
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            pick = meta.get("approved")
            if meta["kind"] != "skin" or not pick or not self._matches(item_id, meta, q):
                continue
            path = self.library.run_dir(item_id, pick["run"]) / f"try-{pick['try']}.png"
            if not path.is_file():
                continue
            full = self.file_url(path)
            items.append(
                {
                    "id": item_id,
                    "fingerprint": meta.get("fingerprint"),
                    "full": full,
                    "thumb": full.replace("/files/", "/thumbs/", 1),
                }
            )
        items.sort(key=lambda item: item["id"])
        return {"count": len(items), "items": items}

    def unlock(self, meme_id: str) -> dict:
        self._known(meme_id)
        self.library.unlock(meme_id)
        self.write_picks()
        return {"ok": True}

    def approve(self, meme_id: str, run_number: int, try_number: int) -> dict:
        self._known(meme_id)
        try:
            path = self._approve(meme_id, run_number, try_number)
        except Locked as error:
            raise HttpError(HTTPStatus.CONFLICT, str(error)) from error
        except KeyError as error:
            raise HttpError(HTTPStatus.NOT_FOUND, str(error.args[0])) from error
        self.write_picks()
        return {"saved": path.name}

    def shared(self, meta: dict) -> bool:
        """Only SKINs of a registered collection go in a gallery; the rest stay on this machine."""
        return (
            meta.get("source") != "upload" and for_unit(self.entries, meta.get("unit")) is not None
        )

    def _outputs(self, entry: Entry | None) -> tuple[Path, Path, Path]:
        """(approved PNGs, gallery WebPs, picks file) for a collection; the first keeps the
        top-level folders, later ones get a <slug>/ folder in each."""
        if entry is None or entry.legacy_paths:
            return self.collection_out, self.gallery_out, self.picks_file
        return (
            self.collection_out / entry.slug,
            self.gallery_out / entry.slug,
            self.picks_file.parent / entry.slug / self.picks_file.name,
        )

    def _approve(self, item_id: str, run_number: int, try_number: int) -> Path:
        meta = self.library.meta(item_id)
        if self.shared(meta):
            skins, gallery, _ = self._outputs(for_unit(self.entries, meta.get("unit")))
            path = self.library.approve(item_id, run_number, try_number, skins)
            to_webp(path, gallery / f"{path.stem}.webp")
        else:  # your own NFTs and uploads: collection/mine/, never the shared gallery
            path = self.library.approve(item_id, run_number, try_number, self.mine_out)
        return path

    def write_picks(self) -> Path:
        """Rewrite each collection's tracked list of approved picks; this library is the truth
        for its own items. Returns the first collection's file.

        Entries whose item isn't in this library came from other contributors and are kept.
        """
        local = set(self.library.list_memes())
        mine: dict[Path, dict] = {}
        for item_id in local:
            meta = self.library.meta(item_id)
            if meta["kind"] == "skin" and meta.get("approved") and self.shared(meta):
                _, _, file = self._outputs(for_unit(self.entries, meta.get("unit")))
                mine.setdefault(file, {})[meta["fingerprint"]] = {
                    "item": item_id,
                    "run": meta["approved"]["run"],
                    "try": meta["approved"]["try"],
                }
        files = {self._outputs(e)[2] for e in self.entries} | {self.picks_file} | set(mine)
        for file in files:
            if not file.is_file() and file not in mine and file != self.picks_file:
                continue  # a collection with no picks anywhere yet: nothing to write
            picks = {}
            if file.is_file():
                picks = {
                    fp: {key: entry[key] for key in ("item", "run", "try") if key in entry}
                    for fp, entry in json.loads(file.read_text()).items()
                    if entry.get("item") not in local
                }
            picks.update(mine.get(file, {}))
            file.parent.mkdir(parents=True, exist_ok=True)
            tmp = file.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(sorted(picks.items())), indent=1) + "\n")
            tmp.replace(file)
        return self.picks_file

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

    def add_meme(self, data: bytes, filename: str) -> dict:
        try:
            meme_id = self.library.add_meme(data, filename, today=date.today())
        except ValueError as error:
            raise HttpError(HTTPStatus.BAD_REQUEST, str(error)) from error
        return {"id": meme_id}

    def _approved_try(self, item_id: str, meta: dict) -> Path | None:
        pick = meta.get("approved")
        if not pick:
            return None
        path = self.library.run_dir(item_id, pick["run"]) / f"try-{pick['try']}.png"
        return path if path.is_file() else None

    def traits(self, limit: int = 48) -> dict:
        """The trait guide with, per trait, approved SKINs to choose its reference from.

        Newest approvals first: they were made under the newest rules."""
        if not self.guide_file.is_file():
            return {"general": {}, "traits": []}
        guide = json.loads(self.guide_file.read_text())
        by_trait: dict[str, list[tuple[float, str, Path]]] = {}
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            path = self._approved_try(item_id, meta) if meta["kind"] == "skin" else None
            if path is None:
                continue
            for trait in meta.get("traits") or []:
                if trait in guide["traits"]:
                    by_trait.setdefault(trait, []).append((path.stat().st_mtime, item_id, path))
        out = []
        for name, entry in guide["traits"].items():
            found = sorted(by_trait.get(name, []), reverse=True)
            refs = set(entry.get("refs", []))
            picked = [f for f in found if f[1] in refs]
            rest = [f for f in found if f[1] not in refs][: max(0, limit - len(picked))]
            out.append(
                {
                    "name": name,
                    "category": entry.get("category", ""),
                    "good": entry.get("good", ""),
                    "bad": entry.get("bad", ""),
                    "refs": list(refs),
                    "by": entry.get("by", ""),
                    "count": len(found),
                    "candidates": [
                        {
                            "item": item_id,
                            "full": self.file_url(path),
                            "thumb": self.file_url(path).replace("/files/", "/thumbs/", 1),
                        }
                        for _, item_id, path in picked + rest
                    ],
                }
            )
        return {"general": guide.get("general", {}), "traits": out}

    def pick_trait_ref(self, trait: str, item_id: str | None) -> dict:
        """Toggle one of the owner's reference SKINs for a trait (None clears them all)."""
        if not self.guide_file.is_file():
            raise HttpError(HTTPStatus.NOT_FOUND, "No trait guide yet.")
        guide = json.loads(self.guide_file.read_text())
        entry = guide["traits"].get(trait)
        if entry is None:
            raise HttpError(HTTPStatus.NOT_FOUND, "No such trait in the guide.")
        if item_id:
            self._known(item_id)
            meta = self.library.meta(item_id)
            if trait not in (meta.get("traits") or []) or not self._approved_try(item_id, meta):
                raise HttpError(HTTPStatus.BAD_REQUEST, "Pick an approved SKIN with that trait.")
            refs = entry.get("refs", []) if entry.get("by") == "owner" else []
            entry["refs"] = (
                [r for r in refs if r != item_id] if item_id in refs else refs + [item_id]
            )
        else:
            entry["refs"] = []
        entry["by"] = "owner"
        tmp = self.guide_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(guide, indent=1, ensure_ascii=False) + "\n")
        tmp.replace(self.guide_file)
        return {"trait": trait, "refs": entry["refs"]}

    def add_skin_image(self, data: bytes, filename: str) -> dict:
        try:
            item_id = self.library.add_skin_image(data, filename, today=date.today())
        except ValueError as error:
            raise HttpError(HTTPStatus.BAD_REQUEST, str(error)) from error
        return {"id": item_id}

    def add_nft(self, asset_id: str | None, pick_random: bool) -> dict:
        if self.collection is None:
            raise HttpError(HTTPStatus.INTERNAL_SERVER_ERROR, "No NFT collection configured.")
        try:
            if pick_random:
                asset = self.collection.random()
            else:
                asset = self.collection.resolve(asset_id or "")
            image, traits = self.collection.fetch(asset)
        except ValueError as error:
            raise HttpError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except Exception as error:  # noqa: BLE001 - network trouble with Koios or IPFS
            raise HttpError(
                HTTPStatus.BAD_GATEWAY, f"Couldn't reach the blockchain or IPFS: {error}"
            ) from error
        item_id = self.library.add_nft(
            image, fingerprint=asset.fingerprint, unit=asset.unit, traits=traits, today=date.today()
        )
        return {"id": item_id}

    def prompt(self, meme_id: str) -> dict:
        """The prompt the next redo sends under today's rules, and the latest run's own."""
        self._known(meme_id)
        meta = self.library.meta(meme_id)
        if meta["kind"] != "skin":
            raise HttpError(HTTPStatus.BAD_REQUEST, "Prompts can be edited for SKINs only.")
        runs = self.library.runs(meme_id)
        saved = self.library.run_dir(meme_id, runs[-1]) / "prompt.txt" if runs else None
        return {
            "current": skin_prompt(
                meta, meme_id, note="", reference_count=len(self.config.references)
            ),
            "last": saved.read_text() if saved and saved.is_file() else None,
        }

    def fraugify(
        self,
        meme_id: str,
        note: str,
        refine: tuple[int, int] | None = None,
        prompt: str | None = None,
    ) -> dict:
        self._known(meme_id)
        # SKIN edits make one try (they come out alike); memes keep the configured tries.
        config = self.config
        if self.library.meta(meme_id)["kind"] == "skin":
            config = replace(self.config, tries_per_run=1)
        try:
            result = run(
                self.library,
                meme_id,
                note=note,
                config=config,
                ledger=self.ledger,
                call_model=self.call_model(),
                chosen_fraug=self.chosen_fraug(),
                refine=refine,
                prompt=prompt,
            )
        except Locked as error:
            raise HttpError(HTTPStatus.CONFLICT, str(error)) from error
        except KeyError as error:
            raise HttpError(HTTPStatus.NOT_FOUND, str(error.args[0])) from error
        except ValueError as error:
            raise HttpError(HTTPStatus.BAD_REQUEST, str(error)) from error
        except CapReached as error:
            raise HttpError(HTTPStatus.PAYMENT_REQUIRED, str(error)) from error
        except Exception as error:  # noqa: BLE001 - the model's own words are the useful message
            raise HttpError(
                HTTPStatus.BAD_GATEWAY, f"The image model failed: {type(error).__name__}: {error}"
            ) from error
        return {
            "run": result.run,
            "tries": [self.file_url(p) for p in result.tries],
            "cost_usd": round(result.cost_usd, 4),
        }

    def pick(self, meme_id: str, run_number: int, try_number: int) -> dict:
        self._known(meme_id)
        try:
            path = self.library.pick(meme_id, run_number, try_number)
        except KeyError as error:
            raise HttpError(HTTPStatus.NOT_FOUND, str(error.args[0])) from error
        return {"url": self.file_url(path), "filename": path.name}

    def library_file(self, url_path: str) -> Path:
        relative = unquote(url_path.removeprefix("/files/"))
        root = self.library.root.resolve()
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.suffix != ".png":
            raise HttpError(HTTPStatus.NOT_FOUND, "No such file.")
        return path

    def _known(self, meme_id: str) -> None:
        try:
            self.library.meme_dir(meme_id)
        except KeyError as error:
            raise HttpError(HTTPStatus.NOT_FOUND, str(error.args[0])) from error


def make_handler(app: App) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # quieter console
            if "/api/" in self.path and self.command == "POST":
                super().log_message(format, *args)

        def do_GET(self) -> None:
            self._handle(self._get)

        def do_POST(self) -> None:
            self._handle(self._post)

        def _handle(self, route) -> None:
            try:
                self._check_host()
                route(urlsplit(self.path).path)
            except HttpError as error:
                self._json({"error": str(error)}, error.status)
            except Exception as error:  # noqa: BLE001 - never leave the page hanging
                self._json({"error": f"Server error: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def _check_host(self) -> None:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host not in ("127.0.0.1", "localhost"):
                raise HttpError(HTTPStatus.FORBIDDEN, "Only reachable as 127.0.0.1 or localhost.")

        def _get(self, path: str) -> None:
            if path in ("/", "/index.html", "/traits"):
                name = "traits.html" if path == "/traits" else "index.html"
                page = resources.files("fraug").joinpath(f"static/{name}").read_bytes()
                self._send(page, "text/html; charset=utf-8")
            elif _PROMPT_ROUTE.match(path):
                self._json(app.prompt(unquote(_PROMPT_ROUTE.match(path).group(1))))
            elif path == "/api/traits":
                self._json(app.traits())
            elif path == "/api/state":
                self._json(app.state())
            elif path == "/api/gallery":
                query = parse_qs(urlsplit(self.path).query)
                self._json(app.gallery(query.get("q", [""])[0].strip().lower()[:100]))
            elif path == "/api/review":
                query = parse_qs(urlsplit(self.path).query)
                status = query.get("status", ["pending"])[0]
                offset = int(query.get("offset", ["0"])[0])
                limit = min(5000, int(query.get("limit", ["20"])[0]))
                q = query.get("q", [""])[0].strip().lower()[:100]
                self._json(app.review(status, offset, limit, q))
            elif path.startswith("/thumbs/"):
                self._send(app.thumbnail(path), "image/jpeg")
            elif path.startswith("/files/"):
                file = app.library_file(path)
                self._send(file.read_bytes(), mimetypes.guess_type(file.name)[0] or "image/png")
            else:
                raise HttpError(HTTPStatus.NOT_FOUND, "Not found.")

        def _post(self, path: str) -> None:
            if self.headers.get("X-Fraug") != "1":
                raise HttpError(HTTPStatus.FORBIDDEN, "Requests must come from the fraug page.")
            body = self._body()
            if path == "/api/memes":
                filename = unquote(self.headers.get("X-Filename") or "meme.png")
                self._json(app.add_meme(body, filename))
                return
            if path == "/api/traits/pick":
                data = self._json_body(body)
                item = data.get("item")
                self._json(app.pick_trait_ref(str(data.get("trait", ""))[:100], item and str(item)))
                return
            if path == "/api/skins":
                filename = unquote(self.headers.get("X-Filename") or "character.png")
                self._json(app.add_skin_image(body, filename))
                return
            if path == "/api/review/bulk":
                data = self._json_body(body)
                ids = lambda key: [str(i) for i in data.get(key, [])][:500]  # noqa: E731
                raw = data.get("reasons") or {}
                reasons = {
                    str(k): [str(r) for r in v][:7] for k, v in raw.items() if isinstance(v, list)
                }
                self._json(app.bulk_review(ids("approve"), ids("redo"), ids("aside"), reasons))
                return
            if path == "/api/review/rerun-aside":
                self._json(app.rerun_aside())
                return
            if path == "/api/balance":
                data = self._json_body(body)
                try:
                    usd = float(data["usd"])
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(HTTPStatus.BAD_REQUEST, "Balance needs a number.") from error
                if not 0 <= usd < 100000:
                    raise HttpError(HTTPStatus.BAD_REQUEST, "That balance looks wrong.")
                save_balance(app.balance_file, usd=usd, now=datetime.now())
                self._json({"balance": estimated_balance(app.balance_file, app.ledger)})
                return
            if path == "/api/fraug":
                data = self._json_body(body)
                self._json(app.choose_fraug(data.get("url"), bool(data.get("reset"))))
                return
            if path == "/api/nfts":
                data = self._json_body(body)
                self._json(app.add_nft(str(data.get("id", ""))[:200], bool(data.get("random"))))
                return
            match = _MEME_ROUTE.match(path)
            if not match:
                raise HttpError(HTTPStatus.NOT_FOUND, "Not found.")
            meme_id, action = unquote(match.group(1)), match.group(2)
            data = self._json_body(body)
            if action == "runs":
                refine = data.get("refine")
                try:
                    refine = (int(refine["run"]), int(refine["try"])) if refine else None
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "refine needs a run and a try."
                    ) from error
                prompt = data.get("prompt")
                prompt = str(prompt)[:20000] if prompt else None
                note = str(data.get("note", ""))[:2000]
                self._json(app.fraugify(meme_id, note, refine, prompt))
            elif action == "unlock":
                self._json(app.unlock(meme_id))
            elif action == "aside":
                app._known(meme_id)
                try:
                    app.library.set_aside(meme_id, bool(data.get("aside", True)))
                except Locked as error:
                    raise HttpError(HTTPStatus.CONFLICT, str(error)) from error
                self._json({"ok": True})
            elif action == "restart":
                self._json(app.restart(meme_id))
            elif action == "approve":
                try:
                    run_number, try_number = int(data["run"]), int(data["try"])
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "Approve needs a run and a try."
                    ) from error
                self._json(app.approve(meme_id, run_number, try_number))
            else:
                try:
                    run_number, try_number = int(data["run"]), int(data["try"])
                except (KeyError, TypeError, ValueError) as error:
                    raise HttpError(
                        HTTPStatus.BAD_REQUEST, "Pick needs a run and a try."
                    ) from error
                self._json(app.pick(meme_id, run_number, try_number))

        def _body(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_UPLOAD_BYTES:
                raise HttpError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "That file is over 25 MB.")
            return self.rfile.read(length)

        @staticmethod
        def _json_body(body: bytes) -> dict:
            try:
                data = json.loads(body or b"{}")
            except ValueError as error:
                raise HttpError(HTTPStatus.BAD_REQUEST, "Request body isn't JSON.") from error
            if not isinstance(data, dict):
                raise HttpError(HTTPStatus.BAD_REQUEST, "Request body must be a JSON object.")
            return data

        def _json(self, data: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            self._send(json.dumps(data).encode(), "application/json", status)

        def _send(self, data: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

    return Handler


def make_server(app: App, *, port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((HOST, port), make_handler(app))


def main() -> None:
    from fraug.settings import require

    settings = require()  # no local settings yet: stop and say "make init"
    app = App(
        library_root=ROOT / "library",
        ledger=ROOT / "data" / "ledger.jsonl",
        config=Config.load(ROOT / "config.json", cap_usd=settings.monthly_cap_usd),
        collection=make_active_collection(ROOT),
    )
    server = make_server(app)
    print(f"fraug meme machine: http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
