"""The instruction sent to the image model alongside the meme and the fraug references."""

from fraug.playbook import GENERAL, kept_traits, trait_rules, variant_rules

_BASE = (
    "Image 1 is a meme. {refs} a fraug: a small handmade clay frog character. "
    "Fraugs are a species, so each fraug you draw may differ in color, size, clothing and "
    "expression, but must clearly be the same kind of clay frog: same body shape, same "
    "clay texture and same face style as the reference. "
    "Recreate image 1 with every person or character replaced by a fraug. Each fraug takes "
    "the pose, gesture, expression, clothing and position of the one it replaces. Keep "
    "everything else in image 1 the same: framing, background, objects, lighting, and any "
    "text or captions, letter for letter."
)


_CHOSEN = (
    "Image 1 is a meme. {refs} the fraug to use: one specific handmade clay frog character. "
    "Recreate image 1 with every person or character replaced by this exact fraug. Every "
    "copy keeps the fraug's exact colors, markings, ears, accessories and other features "
    "from the reference, so they are all clearly the same fraug, and takes the pose, "
    "gesture, expression and position of the one it replaces (it may also wear that one's "
    "clothing where it fits). Keep everything else in image 1 the same: framing, "
    "background, objects, lighting, and any text or captions, letter for letter."
)


def build_prompt(*, note: str, reference_count: int, chosen: bool = False) -> str:
    """Meme prompt. chosen=True: the reference is one specific fraug everyone must become."""
    if reference_count == 1:
        refs = "Image 2 shows"
    else:
        refs = f"Images 2 to {reference_count + 1} show"
    prompt = (_CHOSEN if chosen else _BASE).format(refs=refs)
    note = note.strip()
    if note:
        prompt += f"\n\nExtra direction from the user: {note}"
    return prompt


_MUTATION = (
    "{base} the fraug: a small handmade clay frog character, as a profile picture. "
    "Image {last} is {figure}. "
    "Make a new fraug profile picture in which the fraug has absorbed the figure from image "
    "{last} like a mutation. The fraug is the base: keep its head shape, big round white "
    "eyes, wide clay mouth, clay texture and its head-and-shoulders framing and pose from "
    "image 1, filling the square frame the same way. "
    "Frog first: the head stays a frog head, with the big round white eyes sitting on top of "
    "a wide flat head and a long, wide, flat frog mouth. No rat snout, no nose of any kind, "
    "no teeth of any kind (no buck teeth, no silver or gold teeth, no grills), no whiskers, "
    "no ears unless a rule below asks for them, and no tag or label clipped to the head. "
    "Arms stay slim "
    "and in proportion, like fraug's own clay arms, never bulky or oversized. "
    "Most of the skin stays fraug's green "
    "clay (unless a rule below recolors it); the figure's colors and patterns appear as patches "
    "on it, not a full recolor. "
    "Then mutate it with the figure's costume: its horns, hair or tail may sprout from the "
    "fraug, and its clothing, accessories, jewelry, headwear and props are fused onto the "
    "fraug. Use the figure's background color. It must still read instantly as a fraug, and "
    "anyone who knows the figure should recognize which one it absorbed. Do not copy the "
    "figure's composition, and do not draw a small frog wearing a costume."
)


def house_style_traits(traits: list[str]) -> list[str]:
    return kept_traits(traits)


# What the last image is, by where it came from. The shared collection's wording is the tuned one.
FIGURES = {
    "collection": "a 3D toy figure from an NFT collection",
    "nft": "a character from an NFT collection",
    "upload": "a character: an NFT, a toy, a drawing or a photo of one",
}


def build_mutation_prompt(
    *,
    note: str,
    reference_count: int,
    traits: list[str],
    source: str = "collection",
    seed: str = "",
) -> str:
    """Prompt for images ordered: fraug references first, the figure last.

    source: "collection" (the shared NFT collection), "nft" (another Cardano NFT) or "upload".
    Whatever the source, the result is always a fraug profile picture. seed (the fingerprint
    or item id) picks the per-NFT variety choices, so redos of one NFT stay consistent."""
    raw_traits = list(traits)
    traits = house_style_traits(traits)
    if reference_count == 1:
        base = "Image 1 shows"
    else:
        base = f"Images 1 to {reference_count} show"
    figure = FIGURES[source]
    prompt = _MUTATION.format(base=base, last=reference_count + 1, figure=figure) + " " + GENERAL
    rules = trait_rules(raw_traits) + variant_rules(raw_traits, seed)
    if rules:
        prompt += " " + " ".join(rules)
    if traits:
        prompt += f" The figure's listed traits are: {', '.join(traits)}."
    note = note.strip()
    if note:
        prompt += f"\n\nExtra direction from the user: {note}"
    return prompt


def build_refine_prompt(*, note: str) -> str:
    """Edit one approved-looking try: keep everything, change only what the note says."""
    return (
        "Image 1 is a finished profile picture of a handmade clay character. Keep everything in "
        "it exactly as it is: the character's design, face, pose, colors, clay texture, the "
        "framing, the lighting and the background. Change only this: "
        f"{note.strip()}"
    )
