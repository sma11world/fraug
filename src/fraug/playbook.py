"""Learned rules for SKINs (playbook/skins.md).

General rules go into every SKIN prompt; per-trait rules only when the NFT has that trait.
"""

# Traits never drawn, so never even listed to the model.
DROPPED_TRAIT_WORDS = ("tag", "teeth", "tooth", "nose", "whisker", "ear")

GENERAL = (
    "Strict house style. Never draw: any tag or label (nothing clipped to the head), any ears "
    "(no mouse ears, no animal ears, no ears on the hood), any nose (no animal nose, no clown "
    "nose), any teeth, any whiskers. Eyes are never doubled and never seen through lenses: "
    "any glasses, goggles, visor or VR set has solid, opaque dark lenses, and fraug's own big "
    "white eyes sit on top of the head above it. At most one eyewear item. Relaxed pose: arms "
    "slim and at the sides, hands away from the face. The hood or headwear has no ears at "
    "all, even if the figure's hood has big round ears. "
    "Headwear and hoods are plain: no animal face, muzzle, snout patch, mouth or face mask "
    "drawn on or over fraug's face; the whole face from the eyes down stays fraug's green "
    "clay. "
    "Background: copy the figure's photo backdrop exactly, a plain flat wall of its color, "
    "bright and evenly lit like the figure's photo. Never black or dark, no fog, no fuzzy "
    "glow or halo of light around the character, no vignette, no rim light; the edges of the "
    "character stay crisp against the backdrop."
)

TRAITS = {
    "Snorkel": "The orange snorkel mask sits on fraug's forehead or over the eyes with solid "
    "black lenses; fraug's eyes stay on top of the head, never visible through the mask.",
    "Angry Eyes": "Fraug's own round white eyes, each with a heavy slanted clay brow above it; "
    "no squinting or X eyes.",
    "Grey Body": "Grey clay patches over fraug's green body; the face and chest stay green.",
    "Clown Head": "Green curly clown-hair tufts at the sides of fraug's head; no clown nose.",
    "Yellow Head": "The yellow goes on the headwear only; fraug's face stays green.",
    "Cheese Head": "A yellow cheese-wedge hat with holes sits on top of fraug's head; the face "
    "stays green.",
    "Fly Tongue": "A small black fly held at the corner of fraug's flat mouth; no teeth.",
    "Platypus Tail": "The tail shows behind fraug's shoulder, in proportion.",
    "Kong": "A plain black fur hood around fraug's head; no gorilla face, muzzle or mask.",
    "Black Cat Head": "Black Cat Head is the figure's face, not headwear: fraug's green frog "
    "face replaces it completely. No black on fraug's face, no dark face left inside the hood "
    "opening, no cat face, nose, whiskers or muzzle; keep only the headwear the figure wears.",
    "Orange Cat Head": "Orange Cat Head is the figure's face, not headwear: fraug's green frog "
    "face replaces it completely. No orange patches or whisker marks on fraug's face and no "
    "cat face on the hood; keep only the headwear the figure wears.",
    "Green Octopus Head": "Green Octopus Head is the figure's face, not headwear: fraug's green "
    "frog face with a few short green tentacles hanging from the cheeks and jaw like a beard. "
    "No tentacles over the eyes or forehead; the face stays uncovered. Keep the figure's own "
    "headwear.",
    "Red Space Sword Tail": "The tail shows behind fraug's shoulder, in proportion.",
}

# Traits the review history shows needing redos most (pilot weighting).
TROUBLE = tuple(TRAITS)


def kept_traits(traits: list[str]) -> list[str]:
    return [t for t in traits if not any(w in t.lower() for w in DROPPED_TRAIT_WORDS)]


def trait_rules(traits: list[str]) -> list[str]:
    return [TRAITS[t] for t in traits if t in TRAITS]


# Reject reasons you can tick in the review grid. Each adds a targeted fix to the redo,
# and every tick is recorded so repeated patterns can become permanent rules (make rules).
REASONS = {
    "ears": "Absolutely no ears of any kind anywhere: not on the head, not on the hood.",
    "muzzle": "No nose, muzzle, snout or animal face on fraug: the face from the eyes down is "
    "plain green clay.",
    "teeth": "No teeth and no whiskers at all; the mouth is a closed flat frog mouth.",
    "eyes": "Fraug's two big white eyes appear exactly once, on top of the head; any eyewear "
    "has solid opaque lenses and nothing shows through it.",
    "background": "Flat bright backdrop in the figure's own color; no black, no glow, no fog, "
    "no vignette.",
    "frog": "More frog: fraug's wide flat frog head and long flat mouth, mostly green clay; the "
    "figure contributes only its costume.",
    "other": "",
}
