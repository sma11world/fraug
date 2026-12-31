"""Where a figure comes from: the character's pfp collections, other Cardano pfps and uploads.

    cardano.py    asset IDs, fingerprints, Koios and IPFS reads (read-only), a collection's index
    registry.py   the collections, the active one, and `make add-collection`

Every figure becomes one Subject. Lookups read public chain data only and never spend.
"""

from __future__ import annotations

import random as _random
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from fraug.character import NO_COLLECTION, Character, CollectionRules, hand_traits
from fraug.sources.cardano import Asset, Collection

Kind = Literal["collection", "nft", "upload"]


@dataclass(frozen=True)
class Subject:
    """The figure the character absorbs, and where it came from."""

    kind: Kind
    image: bytes  # as fetched or uploaded; the library converts it to PNG
    traits: tuple[str, ...]  # metadata order; {"Hat": "Beanie"} becomes "Hat: Beanie"
    fingerprint: str | None = None  # asset1…; None for uploads
    unit: str | None = None  # policy + name hex; None for uploads
    collection: str | None = None  # the character's collection slug, when kind == "collection"


def collection_of(unit: str | None, character: Character) -> CollectionRules | None:
    """The character's collection a unit hex (or a policy) belongs to, if any."""
    policy = unit[:56] if unit else None
    return next((c for c in character.collections.values() if c.policy == policy), None)


def of_asset(asset: Asset, source: Collection, *, character: Character) -> Subject:
    """The subject for an asset already resolved from `source` (fetched once, then cached)."""
    image, traits = source.fetch(asset)
    own = collection_of(asset.policy, character)
    if own and not traits:  # none on-chain: the collection's traits.json may have them
        traits = hand_traits(character.root, own.slug, asset.fingerprint)
    return Subject(
        kind="collection" if own else "nft",
        image=image,
        traits=tuple(traits),
        fingerprint=asset.fingerprint,
        unit=asset.unit,
        collection=own.slug if own else None,
    )


def nft(text: str, source: Collection, *, character: Character) -> Subject:
    """An asset1… fingerprint, a unit hex or (in `source`'s collection) a name hex. A unit from a
    policy that isn't one of the character's collections gives kind="nft". Raises ValueError
    with a plain-words message for anything that isn't an asset."""
    return of_asset(source.resolve(text), source, character=character)


def random_nft(
    source: Collection, *, character: Character, rng: _random.Random | None = None
) -> Subject:
    """A random asset of `source`'s collection."""
    return of_asset(source.random(rng), source, character=character)


def upload(data: bytes) -> Subject:
    """A picture the user gives: no traits, no IDs, never in a gallery."""
    return Subject(kind="upload", image=data, traits=())


def rules_for(subject: Subject | dict, character: Character) -> CollectionRules:
    """The rules to draw it with: its own collection's, else the default collection's (other
    pfps and uploads). Also takes a library item's meta, which has `unit` and maybe `source`."""
    if isinstance(subject, dict):
        unit = None if subject.get("source") == "upload" else subject.get("unit")
    else:
        unit = subject.unit
    return collection_of(unit, character) or character.collection


def kind_of(meta: dict, character: Character) -> Kind:
    """Where a library item's figure came from: one of the character's collections, another
    pfp, or an upload. (A Subject knows its kind; a stored item is asked here.)"""
    if meta.get("source") == "upload":
        return "upload"
    return "collection" if collection_of(meta.get("unit"), character) else "nft"


def active_collection(character: Character, root: Path) -> CollectionRules:
    """The collection the tools work on: your choice in data/settings.json, else the default
    (NO_COLLECTION if there is none)."""
    from fraug.sources.registry import active

    return character.collections[active(root).slug] if character.collections else NO_COLLECTION
