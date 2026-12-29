"""The instructions sent to the image model, built from the character's templates and rules.

All wording about the character lives in character/. What's left here is the engine's own:
which image is which, and how a figure that isn't from the character's collection is described.
"""

from collections.abc import Sequence

from fraug.character import Character, CollectionRules

# What the last image is, for figures from outside the character's collections. A figure from a
# collection is described by that collection's `figure`.
FIGURES = {
    "nft": "a character from an NFT collection",
    "upload": "a character: an NFT, a toy, a drawing or a photo of one",
}


def _with_note(prompt: str, note: str) -> str:
    note = note.strip()
    return f"{prompt}\n\nExtra direction from the user: {note}" if note else prompt


def build_prompt(
    *, character: Character, note: str, reference_count: int, chosen: bool = False
) -> str:
    """Meme prompt: image 1 is the meme, the references follow.

    chosen=True: the reference is one specific look of the character that everyone becomes."""
    if reference_count == 1:
        refs = "Image 2 shows"
    else:
        refs = f"Images 2 to {reference_count + 1} show"
    template = character.templates.meme_chosen if chosen else character.templates.meme
    prompt = template.format(refs=refs, name=character.name, description=character.description)
    return _with_note(prompt, note)


def build_mutation_prompt(
    *,
    character: Character,
    note: str,
    reference_count: int,
    traits: Sequence[str],
    source: str = "collection",
    seed: str = "",
    collection: CollectionRules | None = None,
) -> str:
    """PFP prompt for images ordered: the character's references first, the figure last.

    source: "collection" (the character's collection), "nft" (another NFT) or "upload".
    Whatever the source, the result is always the character. seed (the fingerprint or item id)
    picks the per-NFT variety choices, so redos of one NFT stay consistent. collection: whose
    trait rules apply; the character's default collection if not given."""
    rules = collection or character.collection
    if reference_count == 1:
        base = "Image 1 shows"
    else:
        base = f"Images 1 to {reference_count} show"
    figure = rules.figure if source == "collection" else FIGURES[source]
    prompt = character.templates.pfp.format(base=base, last=reference_count + 1, figure=figure)
    prompt += " " + character.general
    extra = rules.trait_rules(traits) + rules.variant_rules(traits, seed)
    if extra:
        prompt += " " + " ".join(extra)
    kept = rules.kept_traits(traits)
    if kept:
        prompt += f" The figure's listed traits are: {', '.join(kept)}."
    return _with_note(prompt, note)


def build_refine_prompt(*, character: Character, note: str) -> str:
    """Edit one try: keep everything, change only what the note says."""
    return character.templates.refine.format(
        note=note.strip(), name=character.name, description=character.description
    )
