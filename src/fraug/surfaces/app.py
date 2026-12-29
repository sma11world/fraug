"""App: what the local page can do, as JSON-ready answers. page.py only routes to it."""

from __future__ import annotations

import re
from pathlib import Path

from fraug.engine import RunResult
from fraug.gallery import Gallery
from fraug.surfaces.desk import Desk
from fraug.surfaces.studio import NotFound, Studio
from fraug.teach import Teach
from fraug.teach.evidence import TraitRecord
from fraug.teach.review import Review

MOST_PICTURES = 48  # per trait and kind on /teach
MOST_TRIES = 5  # SKINs per click of Try it (paid)


class App(Desk):
    """The page's service: the publishing desk, reviewing and the Studio's actions, each answered
    in the page's words (URLs instead of paths).

    Built from a Studio (`fraug run`), or from the parts, as the tests do."""

    def __init__(
        self,
        *,
        studio: Studio | None = None,
        library_root: Path | None = None,
        ledger: Path | None = None,
        config=None,
        call_model=None,
        character=None,
        collection=None,
    ):
        studio = studio or Studio.build(
            library_root=library_root,
            ledger=ledger,
            config=config,
            model=call_model,
            character=character,
            collection=collection,
        )
        super().__init__(studio)
        self.reviews = Review(
            studio, approve_all=self.approve_all, url=self.file_url, thumb=self.thumb_url
        )
        self.teach = Teach(studio)

    def choose_fraug(self, url: str | None, reset: bool) -> dict:
        if reset:
            self.studio.choose_look(None)
            return {"fraug": None}
        if not url or not url.startswith("/files/"):
            raise NotFound("Pick one of your saved tries.")
        self.studio.choose_look(self.library_file(url))
        return {"fraug": {"url": url}}

    def add_meme(self, data: bytes, filename: str) -> dict:
        return {"id": self.studio.add_meme(data, filename)}

    def add_skin_image(self, data: bytes, filename: str) -> dict:
        return {"id": self.studio.add_upload(data, filename)}

    def add_nft(self, asset_id: str | None, pick_random: bool) -> dict:
        return {"id": self.studio.add_nft(asset_id, random=pick_random)}

    def prompt(self, meme_id: str) -> dict:
        """The prompt the next redo sends under today's rules, and the latest run's own."""
        return self.studio.prompt(meme_id)

    def fraugify(
        self,
        meme_id: str,
        note: str,
        refine: tuple[int, int] | None = None,
        prompt: str | None = None,
    ) -> dict:
        return self._made(self.studio.make(meme_id, note=note, refine=refine, prompt=prompt))

    def _made(self, result: RunResult) -> dict:
        return {
            "run": result.run,
            "tries": [self.file_url(p) for p in result.tries],
            "cost_usd": round(result.cost_usd, 4),
        }

    # --- reviewing ---------------------------------------------------------------------
    @property
    def redoing(self) -> set[str]:
        return self.reviews.redoing

    def review(self, status: str, offset: int, limit: int, q: str = "") -> dict:
        return self.reviews.queue(status, offset, limit, q)

    def bulk_review(self, approve_ids, redo_ids, aside_ids=(), reasons=None) -> dict:
        return self.reviews.bulk(approve_ids, redo_ids, aside_ids, reasons)

    def rerun_aside(self) -> dict:
        return self.reviews.rerun_aside()

    def set_aside(self, meme_id: str, aside: bool) -> dict:
        self.reviews.set_aside(meme_id, aside)
        return {"ok": True}

    def restart(self, meme_id: str) -> dict:
        result, archive = self.reviews.restart(meme_id)
        return {**self._made(result), "archived": archive.name if archive else None}

    # --- teaching ----------------------------------------------------------------------
    def teaching(self) -> dict:
        """Every trait of the collection being taught, the ones that need a rule first."""
        found = self.teach.records()
        return {
            "collection": self.teach.slug,
            "rate": found[0].collection_rate if found else 0,
            "redoing": len(self.redoing),
            "problem": self.reviews.problem,
            "traits": self._trait_cards(found),
        }

    def preview_rule(self, trait: str, text: str) -> dict:
        self.teach.record(trait)
        return {"prompt": self.teach.preview(trait, text)}

    def save_rule(self, trait: str, text: str, expected: str) -> dict:
        return self._trait_cards([self.teach.save_rule(trait, text, expected=expected)])[0]

    def star(self, trait: str, fingerprint: str | None) -> dict:
        record = self.teach.record(trait)
        self.teach.toggle_reference(trait, fingerprint)
        return self._trait_cards([record])[0]

    def try_rule(self, trait: str, most: int) -> dict:
        """Paid: one try each for SKINs waiting without this rule, never more than the button
        said (`most`)."""
        self.teach.record(trait)
        if not 0 < most <= MOST_TRIES:
            raise ValueError(f"Try between 1 and {MOST_TRIES} SKINs.")
        started = self.reviews.try_rule(self._to_try(self.teach.to_try(), trait)[:most])
        if not started:
            raise ValueError("No waiting SKIN is left to try this rule on.")
        return {"started": started}

    def _to_try(self, waiting: dict[str, list[str]], trait: str) -> list[str]:
        free = [item for item in waiting.get(trait, []) if item not in self.redoing]
        return free[:MOST_TRIES]

    def _trait_cards(self, found: list[TraitRecord]) -> list[dict]:
        words, proposals, approved = (
            self.teach.guide(),
            self.teach.proposals(),
            self.teach.approved(),
        )
        starred, waiting = self.teach.reference_pictures(), self.teach.to_try()
        cards = []
        for record in found:
            about, proposed = words.get(record.trait, {}), proposals.get(record.trait)
            pictures = approved.get(record.trait, [])
            tries = len(self._to_try(waiting, record.trait))
            cards.append(
                {
                    "trait": record.trait,
                    "needs_rule": record.candidate,
                    "judged": record.judged,
                    "failed": record.failed,
                    "waiting": record.waiting,
                    "reasons": [list(pair) for pair in record.reasons],
                    "notes": list(record.notes),
                    "rule": record.rule,
                    "try": {
                        "skins": tries,
                        "cost_usd": round(tries * self.config.price_per_image_usd, 4),
                    },
                    "proposal": proposed and {"text": proposed.text, "why": proposed.why},
                    "good": about.get("good", ""),
                    "bad": about.get("bad", ""),
                    "by": about.get("by", ""),
                    "refs": [
                        {"fingerprint": fp, **self.picture(starred.get(fp))}
                        for fp in about.get("refs", [])
                    ],
                    "rejected": [self.picture(p) for p in record.rejected[:MOST_PICTURES]],
                    "approved_count": len(pictures),
                    "approved": [
                        {"fingerprint": fp, **self.picture(p)} for fp, p in pictures[:MOST_PICTURES]
                    ],
                }
            )
        return cards

    def picture(self, path: Path | None) -> dict:
        if path is None:
            return {"thumb": None, "full": None}
        if path.is_relative_to(self.library.root):
            return {"thumb": self.thumb_url(path), "full": self.file_url(path)}
        shared = self.shared_url(path.parent.parent.name, path.stem)
        return {"thumb": shared, "full": shared}

    def gallery_file(self, name: str) -> Path:
        """A shared picture, from <slug>/<fingerprint>.webp."""
        match = re.fullmatch(r"([0-9a-f]{8})/(asset1[a-z0-9]+)\.webp", name)
        path = Gallery.at(match[1], self.root).picture(match[2]) if match else None
        if path is None:
            raise NotFound("No such file.")
        return path
