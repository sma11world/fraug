"""What people approved and rejected, by trait, for one collection.

Each NFT counts once per trait: its first run under the trait's rule in force. So a trait's
record starts again when its rule changes, which is how you see whether the new rule works.
Claude's prescreen verdicts are never counted. Spec: spec/SPEC-teach.md, "The evidence".
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fraug.character import Character, CollectionRules
from fraug.engine import Library
from fraug.sources import collection_of

# When a trait needs a rule (or a better one).
MIN_JUDGED = 5
MIN_RATE = 0.2
TIMES_COLLECTION = 1.5

_MARK = re.compile(r"^\[(edited prompt|refine run (\d+) try \d+)\] ?")
Outcome = Literal["passed", "failed", "waiting"]


def decision(meta: dict, run: int) -> tuple[str, list[str]] | None:
    """What a person decided about that run: ("pass"|"redo", reasons), or None if undecided.

    Going back to a run and approving it outranks having redone it without ticking a reason."""
    rejects = [r for r in meta.get("rejects", []) if r["run"] == run]
    for reject in rejects:
        if reject["reasons"]:
            return "redo", reject["reasons"]
    pick = meta.get("approved") or meta.get("previously_approved")
    if pick and pick["run"] == run:
        return "pass", []
    if rejects or (pick and pick["run"] > run and run not in meta.get("retried", [])):
        return "redo", []
    return None


@dataclass(frozen=True)
class TraitRecord:
    trait: str
    rule: str  # "" when it has none
    judged: int
    failed: int
    waiting: int
    collection_rate: float
    reasons: tuple[tuple[str, int], ...]  # chips ticked, most often first
    notes: tuple[str, ...]  # what people typed, newest first
    rejected: tuple[Path, ...]  # pictures, newest first
    approved: tuple[Path, ...]

    @property
    def rate(self) -> float:
        return self.failed / self.judged if self.judged else 0.0

    @property
    def candidate(self) -> bool:
        return (
            self.judged >= MIN_JUDGED
            and self.rate >= MIN_RATE
            and self.rate >= TIMES_COLLECTION * self.collection_rate
        )


@dataclass(frozen=True)
class _Run:
    number: int
    folder: Path
    outcome: Outcome
    reasons: tuple[str, ...]
    notes: tuple[str, ...]
    built: bool  # sent the prompt the rules make (not a refine or an edited prompt)

    def under(self, trait: str, rule: str) -> bool:
        """Whether this run was sent exactly this rule for the trait ("" for none)."""
        if not self.built:
            return False
        sent = self.folder / "rules.json"
        if sent.is_file():
            return json.loads(sent.read_text()).get(trait, "") == rule
        if not rule:  # made before runs saved their rules
            return True
        prompt = self.folder / "prompt.txt"
        return prompt.is_file() and rule in prompt.read_text()


@dataclass
class _Tally:
    judged: int = 0
    failed: int = 0
    waiting: int = 0
    reasons: Counter = field(default_factory=Counter)
    notes: list[str] = field(default_factory=list)
    rejected: list[Path] = field(default_factory=list)
    approved: list[Path] = field(default_factory=list)


def _read(path: Path) -> str:
    return path.read_text().strip() if path.is_file() else ""


def _runs(library: Library, item: str, meta: dict) -> list[_Run]:
    folders = library.every_run(item)
    typed = {n: _read(folder / "note.txt") for n, folder in folders.items()}
    numbers = list(folders)
    last = numbers[-1] if numbers else 0
    rejects = meta.get("rejects", [])
    out = []
    for number, folder in folders.items():
        about = [r for r in rejects if r["run"] == number]
        notes = [r["note"] for r in about if r.get("note")]
        if not about:  # redone before notes were recorded: the next run's note says why
            for later in numbers:
                mark = _MARK.match(typed[later])
                refined = int(mark.group(2)) if mark and mark.group(2) else None
                after = later == next((n for n in numbers if n > number), None)
                if refined == number or (refined is None and after):
                    notes.append(_MARK.sub("", typed[later]).strip())
        decided = decision(meta, number)
        if decided:
            outcome = "passed" if decided[0] == "pass" else "failed"
        elif number < last and number in meta.get("retried", []):
            continue  # replaced by "Try it" before anyone judged it
        elif number < last or meta.get("aside"):
            outcome = "failed"
        else:
            outcome = "waiting"
        out.append(
            _Run(
                number,
                folder,
                outcome,
                tuple(reason for r in about for reason in r["reasons"]),
                tuple(n for n in notes if n),
                not _MARK.match(typed[number]),
            )
        )
    return out


def skins(
    library: Library, character: Character, rules: CollectionRules
) -> Iterator[tuple[str, dict]]:
    """(item, meta) of this collection's SKINs, newest first. Never other NFTs or uploads."""
    for item in sorted(library.list_memes(), reverse=True):
        meta = library.meta(item)
        if meta["kind"] != "skin" or meta.get("source") == "upload":
            continue
        own = collection_of(meta.get("unit"), character)
        if own and own.slug == rules.slug:
            yield item, meta


def records(
    library: Library, character: Character, slug: str, *, also: Iterable[str] = ()
) -> list[TraitRecord]:
    """Every trait seen or taught in the collection (and those in `also`), candidates first,
    then worst first."""
    rules = character.collections[slug]
    tallies = {trait: _Tally() for trait in [*rules.traits, *rules.kept_traits(list(also))]}
    judged = failed = 0
    for item, meta in skins(library, character, rules):
        runs = _runs(library, item, meta)
        if runs and runs[0].outcome != "waiting":
            judged += 1
            failed += runs[0].outcome == "failed"
        pick = (meta.get("approved") or {}).get("run")
        for trait in dict.fromkeys(rules.kept_traits(meta.get("traits") or [])):
            tally = tallies.setdefault(trait, _Tally())
            counted = [r for r in runs if r.under(trait, rules.traits.get(trait, ""))]
            if not counted:
                continue
            first = counted[0]
            if first.outcome == "waiting":
                tally.waiting += 1
            else:
                tally.judged += 1
                tally.failed += first.outcome == "failed"
            for run in reversed(counted):
                tally.reasons.update(run.reasons)
                tally.notes += run.notes
                if run.number == pick:
                    tally.approved.append(run.folder / f"try-{meta['approved']['try']}.png")
                elif run.outcome == "failed":
                    tally.rejected.append(run.folder / "try-1.png")
    rate = failed / judged if judged else 0.0
    out = [
        TraitRecord(
            trait=trait,
            rule=rules.traits.get(trait, ""),
            judged=t.judged,
            failed=t.failed,
            waiting=t.waiting,
            collection_rate=rate,
            reasons=tuple(t.reasons.most_common()),
            notes=tuple(dict.fromkeys(t.notes)),
            rejected=tuple(t.rejected),
            approved=tuple(t.approved),
        )
        for trait, t in tallies.items()
    ]
    return sorted(out, key=lambda r: (not r.candidate, -r.rate, -r.judged, r.trait))


def without_rule(library: Library, character: Character, slug: str) -> dict[str, list[str]]:
    """trait -> SKINs nobody approved yet whose newest try wasn't made under the trait's rule,
    oldest first: the ones to try a new rule on."""
    rules = character.collections[slug]
    out: dict[str, list[str]] = {}
    for item, meta in reversed(list(skins(library, character, rules))):
        runs = [] if meta.get("approved") else _runs(library, item, meta)
        for trait in dict.fromkeys(rules.kept_traits(meta.get("traits") or [])) if runs else ():
            rule = rules.traits.get(trait)
            if rule and not runs[-1].under(trait, rule):
                out.setdefault(trait, []).append(item)
    return out


def report(found: list[TraitRecord], slug: str) -> str:
    """The records as Markdown (`fraug rules` -> playbook/report.md)."""

    def why(record: TraitRecord, most: int = 3) -> str:
        return ", ".join(f"{reason} ({n})" for reason, n in record.reasons[:most]) or "—"

    rate = found[0].collection_rate if found else 0.0
    candidates = [r for r in found if r.candidate]
    lines = [
        "# Rules report (made by `fraug rules`; don't edit by hand)",
        "",
        f"Collection {slug}: **{rate:.0%}** of first tries failed. Each trait counts NFTs made "
        "under its rule in force.",
        "",
        "## Traits that need a rule, or a better one",
        "",
        f"At least {MIN_JUDGED} judged, {MIN_RATE:.0%} failed and {TIMES_COLLECTION} times the "
        "collection's rate. Teach them on the page's /teach.",
        "",
    ]
    lines += [
        f"- **{r.trait}**: {r.failed} of {r.judged} failed; {why(r, 1)}" for r in candidates
    ] or ["- None."]
    lines += ["", "## Every judged trait", "", "| Trait | Failed | Judged | Rule | Reasons |"]
    lines.append("|---|---|---|---|---|")
    lines += [
        f"| {r.trait} | {r.rate:.0%} | {r.judged} | {'yes' if r.rule else 'no'} | {why(r)} |"
        for r in found
        if r.judged
    ]
    return "\n".join(lines) + "\n"
