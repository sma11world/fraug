"""Reviewing: the queue, bulk review, set aside, starting over, and background redos.

Approving is publishing, so it comes in as `approve_all` (the desk's). Every redo is one
Studio.make: inside the cap, under the rules in force, and recorded for teaching.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fraug.engine import Locked, RunResult
from fraug.surfaces.studio import Studio, matches
from fraug.teach import prescreen


class Review:
    def __init__(
        self,
        studio: Studio,
        *,
        approve_all: Callable[[list[tuple[str, int, int]]], list[str]],  # returns the skipped
        url: Callable[[Path], str],  # where a library picture is served
        thumb: Callable[[Path], str],
    ):
        self.studio = studio
        self.library = studio.library
        self._approve_all, self._url, self._thumb = approve_all, url, thumb
        # Grid rejects are redone in the background, one try each.
        self.redoing: set[str] = set()
        self.problem = ""  # why the last background redo failed, until the next request
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=4)

    def queue(self, status: str, offset: int, limit: int, q: str = "") -> dict:
        """SKINs that have tries: pending (no approved pick yet), approved or aside."""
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
            if state == status and matches(item_id, meta, q):
                matching.append((item_id, meta))
        matching.sort(key=lambda pair: pair[0])  # stable order while reviewing
        collection = self.studio.collection
        return {
            "counts": {
                "approved": approved_count,
                "aside": aside_count,
                "generated": generated,
                "total": len(collection.index()) if collection and collection.policy else None,
            },
            "redoing": len(self.redoing),
            "matching": len(matching),
            "items": [self._item(*pair) for pair in matching[offset : offset + limit]],
        }

    def _item(self, item_id: str, meta: dict) -> dict:
        runs = []
        for number in reversed(self.library.runs(item_id)):
            tries = self.library.tries(item_id, number)
            note_file = self.library.run_dir(item_id, number) / "note.txt"
            runs.append(
                {
                    "run": number,
                    "note": note_file.read_text() if note_file.exists() else "",
                    "tries": [self._url(p) for p in tries],
                    "thumbs": [self._thumb(p) for p in tries],
                }
            )
        return {
            "id": item_id,
            "fingerprint": meta.get("fingerprint"),
            "input": self._thumb(self.library.input_path(item_id)),
            "approved": meta.get("approved"),
            # Claude's suggestion for the run on show, if it looked (fraug.teach.prescreen).
            "prescreen": prescreen.latest(meta, runs[0]["run"]) if runs else None,
            "runs": runs,
        }

    def set_aside(self, item_id: str, aside: bool) -> None:
        self.studio.known(item_id)
        self.library.set_aside(item_id, aside)

    def restart(self, item_id: str) -> tuple[RunResult, Path | None]:
        """Start over: a fresh run with no note; only if it succeeds are earlier runs archived."""
        self.studio.known(item_id)
        if self.library.meta(item_id).get("approved"):
            raise Locked("This SKIN is approved and locked.")
        result = self.studio.make(item_id)
        return result, self.library.archive_runs(item_id, keep=[result.run])

    def bulk(
        self,
        approve_ids: list[str],
        redo_ids: list[str],
        aside_ids: list[str] = (),
        reasons: dict | None = None,
    ) -> dict:
        """Approve each item's newest try 1; redo rejects (one try); park set-aside items."""
        queued = parked = 0
        for item_id in aside_ids:
            self.studio.known(item_id)
            if self.library.meta(item_id).get("approved"):
                continue
            self.library.set_aside(item_id, True)
            parked += 1
        picks = []
        for item_id in dict.fromkeys(approve_ids):
            self.studio.known(item_id)
            runs = self.library.runs(item_id)
            meta = self.library.meta(item_id)
            if not runs or meta.get("approved") or meta.get("aside") or item_id in self.redoing:
                continue
            picks.append((item_id, runs[-1], 1))
        skipped = self._approve_all(picks)
        for item_id in redo_ids:
            self.studio.known(item_id)
            if not self._claim(item_id, aside=False):
                continue
            fixes = self.studio.character.reasons
            picked = [r for r in (reasons or {}).get(item_id, []) if r in fixes]
            if picked:
                self.library.record_reject(item_id, picked)
            note = " ".join(fixes[r].fix for r in picked if fixes[r].fix)
            self._pool.submit(self._redo, item_id, note, not picked)
            queued += 1
        return {
            "approved": len(picks) - len(skipped),
            "queued": queued,
            "aside": parked,
            "already_shared": len(skipped),
        }

    def rerun_aside(self) -> dict:
        """A fresh try for every set-aside SKIN; each returns to review once it has one."""
        queued = 0
        for item_id in self.library.list_memes():
            meta = self.library.meta(item_id)
            if meta["kind"] == "skin" and meta.get("aside") and self._claim(item_id, aside=True):
                self._pool.submit(self._redo, item_id)
                queued += 1
        return {"queued": queued}

    def try_rule(self, items: list[str]) -> int:
        """One fresh try each, under the rules in force. Replacing a SKIN nobody judged yet
        doesn't count against its traits. Returns how many were started."""
        self.problem = ""
        started = 0
        for item_id in items:
            if self._claim(item_id, aside=None):
                self._pool.submit(self._redo, item_id, retry=True)
                started += 1
        return started

    def _claim(self, item_id: str, *, aside: bool | None) -> bool:
        """Mark an item as being redone, unless it already is or it isn't up for a redo
        (aside=None: whether or not it is set aside)."""
        with self._lock:
            meta = self.library.meta(item_id)
            if item_id in self.redoing or meta.get("approved"):
                return False
            if aside is not None and bool(meta.get("aside")) != aside:
                return False
            self.redoing.add(item_id)
            return True

    def _redo(
        self, item_id: str, note: str = "", record: bool = True, *, retry: bool = False
    ) -> None:
        try:
            unjudged = retry and not self.library.meta(item_id).get("aside")
            replaced = self.library.runs(item_id)
            self.studio.make(item_id, note=note, tries=1, record=record and not unjudged)
            if unjudged and replaced:
                self.library.record_retry(item_id, replaced[-1])
            if self.library.meta(item_id).get("aside"):  # only once the fresh try exists
                self.library.set_aside(item_id, False)
        except Exception as error:  # noqa: BLE001 - shown in the console; the item stays pending
            self.problem = str(error)
            print(f"redo {item_id} failed: {error}", flush=True)
        finally:
            with self._lock:
                self.redoing.discard(item_id)
