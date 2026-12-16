"""Teaching a collection: what keeps failing, why, and the rule that fixes it.

    evidence.py    each trait's record: what people approved and rejected, from the library
    rules.py       change one trait's rule; the rules Claude proposes
    guide.py       the trait guide: what good looks like, with starred references
    review.py      the review queue, bulk review, set aside and background redos
    prescreen.py   Claude's first look at SKINs waiting for review

Claude reads and proposes (`fraug teach`); only a person saves a rule, on the page. The next
picture uses it. Spec: spec/SPEC-teach.md.
"""

from __future__ import annotations

from pathlib import Path

from fraug.engine import pfp_prompt
from fraug.gallery import Gallery
from fraug.sources.registry import NoCollection
from fraug.surfaces.studio import Studio
from fraug.teach import evidence, guide, rules
from fraug.teach.evidence import TraitRecord
from fraug.teach.rules import Proposal, RuleChanged

__all__ = ["Proposal", "RuleChanged", "Teach", "TraitRecord"]


class Teach:
    """The teaching loop for one collection: the one being worked on, unless given."""

    def __init__(self, studio: Studio, *, slug: str | None = None):
        self.studio = studio
        self.slug = slug = slug or studio.slug
        self.gallery = Gallery.at(slug, studio.data_dir.parent)
        self.proposals_file = studio.data_dir / "teach" / slug / "proposals.json"

    @property
    def rules(self):
        """The collection's rules. A character without one has nothing to teach: raises
        NoCollection."""
        if not self.slug:
            raise NoCollection
        return self.studio.character.collections[self.slug]

    @property
    def guide_file(self) -> Path:
        return guide.guide_file(self.studio.character.root, self.slug)

    # --- reading -----------------------------------------------------------------------
    def records(self) -> list[TraitRecord]:
        """Every trait's record, the ones that need a rule first."""
        self.studio.refresh()
        _ = self.rules
        return evidence.records(
            self.studio.library, self.studio.character, self.slug, also=self.guide()
        )

    def record(self, trait: str) -> TraitRecord:
        found = next((r for r in self.records() if r.trait == trait), None)
        if found is None:
            raise ValueError(
                f"No SKIN, rule or guide entry in this collection has the trait {trait!r}."
            )
        return found

    def guide(self) -> dict[str, dict]:
        return guide.load(self.guide_file)

    def to_try(self) -> dict[str, list[str]]:
        """trait -> waiting or set-aside SKINs not made under its rule yet, oldest first."""
        return evidence.without_rule(self.studio.library, self.studio.character, self.slug)

    def approved(self) -> dict[str, list[tuple[str, Path]]]:
        """trait -> (fingerprint, picture) of every approved SKIN that has it, newest first:
        what a reference can be starred from, whatever rule it was made under."""
        found: dict[str, list[tuple[str, Path]]] = {}
        for item, meta in evidence.skins(self.studio.library, self.studio.character, self.rules):
            picture = self.studio.approved_try(item)
            if picture:
                for trait in meta.get("traits") or []:
                    found.setdefault(trait, []).append((meta["fingerprint"], picture))
        for pictures in found.values():
            pictures.sort(key=lambda pair: pair[1].stat().st_mtime, reverse=True)
        return found

    def reference_pictures(self, trait: str | None = None) -> dict[str, Path | None]:
        """The starred references (of one trait, or all) and where their pictures are (None:
        not on this machine)."""
        words = self.guide()
        refs = [fp for t, e in words.items() if trait in (None, t) for fp in e["refs"]]
        local = guide.approved_pictures(self.studio.library) if refs else {}
        return {fp: guide.reference_picture(fp, local, self.gallery) for fp in refs}

    def proposals(self) -> dict[str, Proposal]:
        return rules.load_proposals(self.proposals_file)

    def preview(self, trait: str, text: str) -> str:
        """The full prompt the newest SKIN with this trait would get under this rule. Free,
        writes nothing."""
        self.studio.refresh()
        character = rules.with_collection(
            self.studio.character, rules.with_rule(self.rules, trait, text)
        )
        item, meta = next(
            (
                (item, meta)
                for item, meta in evidence.skins(self.studio.library, character, self.rules)
                if trait in (meta.get("traits") or [])
            ),
            ("", {"unit": self.rules.policy, "traits": [trait]}),  # none made yet
        )
        refs = len(self.studio.config.references)
        return pfp_prompt(character, meta, item, note="", reference_count=refs)

    # --- changing ----------------------------------------------------------------------
    def save_rule(self, trait: str, text: str, *, expected: str) -> TraitRecord:
        """A person's decision: write the rule (or remove it, when empty). Raises RuleChanged
        if it isn't `expected` any more."""
        self.record(trait)
        root = self.studio.character.root
        rules.save_rule(root, self.slug, trait, text, expected=expected)
        rules.save_proposal(self.proposals_file, trait, None)
        return next(
            (r for r in self.records() if r.trait == trait),
            TraitRecord(trait, "", 0, 0, 0, 0.0, (), (), (), ()),  # removed, and never made
        )

    def propose(self, trait: str, text: str, why: str) -> Proposal:
        """Suggest a rule; it waits on the page until a person saves it."""
        self.record(trait)
        rules.with_rule(self.rules, trait, text)  # refuses what couldn't be saved
        made = rules.proposal(text, why)
        rules.save_proposal(self.proposals_file, trait, made)
        return made

    def toggle_reference(self, trait: str, fingerprint: str | None) -> list[str]:
        """Star or unstar an approved SKIN as a reference for the trait; None clears them."""
        starred = self.guide().get(trait, {}).get("refs", [])
        if fingerprint is not None and fingerprint not in starred:
            library = self.studio.library
            if not any(
                meta["fingerprint"] == fingerprint
                and trait in (meta.get("traits") or [])
                and self.studio.approved_try(item)
                for item, meta in evidence.skins(library, self.studio.character, self.rules)
            ):
                raise ValueError("Pick an approved SKIN with that trait.")
        return guide.toggle_reference(self.guide_file, trait, fingerprint)
