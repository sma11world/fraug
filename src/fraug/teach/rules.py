"""Changing one trait's rule, and the rules Claude proposes for a person to save."""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path
from types import MappingProxyType

from fraug.character import Character, CollectionRules, load_character, save_collection

MAX_RULE = 2000  # characters; fraug's longest rule is about 500
_WRITING = threading.Lock()


class RuleChanged(Exception):
    """The rule isn't what the person was looking at any more."""


def tidy(text: str) -> str:
    """One line: rules are joined into one paragraph, and a one-line rule is a one-line diff."""
    return " ".join(text.split())


def with_rule(rules: CollectionRules, trait: str, text: str) -> CollectionRules:
    """These rules with the trait's rule set, or removed when text is empty."""
    text = tidy(text)
    if text and rules.dropped(trait):
        raise ValueError(f"{trait} is never drawn in this collection, so a rule can't help it.")
    if len(text) > MAX_RULE:
        raise ValueError(f"That rule is over {MAX_RULE:,} characters.")
    traits = dict(rules.traits)
    if text:
        traits[trait] = text
    else:
        traits.pop(trait, None)
    return replace(rules, traits=MappingProxyType(traits))


def with_collection(character: Character, rules: CollectionRules) -> Character:
    collections = {**character.collections, rules.slug: rules}
    return replace(character, collections=MappingProxyType(collections))


def save_rule(root: Path, slug: str, trait: str, text: str, *, expected: str) -> None:
    """Write one trait's rule to collections/<slug>/collection.toml, if it is still `expected`."""
    with _WRITING:
        rules = load_character(root).collections[slug]  # from disk, not a copy loaded earlier
        if rules.traits.get(trait, "") != expected:
            raise RuleChanged(
                f"The rule for {trait} changed since you opened it. Reload the page to see it."
            )
        save_collection(root, with_rule(rules, trait, text))


@dataclass(frozen=True)
class Proposal:
    """A rule Claude suggests. It does nothing until a person saves it."""

    text: str
    why: str
    at: str


def load_proposals(path: Path) -> dict[str, Proposal]:
    if not path.is_file():
        return {}
    return {trait: Proposal(**entry) for trait, entry in json.loads(path.read_text()).items()}


def save_proposal(path: Path, trait: str, proposal: Proposal | None) -> None:
    """Keep the newest proposal for a trait; None drops it."""
    with _WRITING:
        kept = load_proposals(path)
        if proposal is None and trait not in kept:
            return
        kept.pop(trait, None)
        if proposal:
            kept[trait] = proposal
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        data = {name: asdict(p) for name, p in kept.items()}
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        os.replace(tmp, path)


def proposal(text: str, why: str, now: datetime | None = None) -> Proposal:
    if not tidy(text):
        raise ValueError("A proposal needs the rule's text.")
    at = (now or datetime.now()).isoformat(timespec="minutes")
    return Proposal(tidy(text), tidy(why)[:MAX_RULE], at)
