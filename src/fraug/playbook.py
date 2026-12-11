"""Learned rules for SKINs (playbook/skins.md).

General rules go into every SKIN prompt; per-trait rules only when the NFT has that trait.
"""

import re

# Traits never drawn, so never even listed to the model (whole words, see _dropped).
DROPPED_TRAIT_WORDS = ("tag", "teeth", "tooth", "nose", "whisker", "ear")

GENERAL = (
    "Strict house style. Never draw: any tag or label (nothing clipped to the head), any ears "
    "(no mouse ears, no animal ears, unless a trait rule below asks for them), any "
    "nose (no animal nose, no clown nose), any teeth, any whiskers. Eyes are never doubled "
    "and never seen through lenses: "
    "any glasses, goggles, visor or VR set has solid, opaque dark lenses, and fraug's own big "
    "white eyes sit on top of the head above it. At most one eyewear item. Relaxed pose: arms "
    "slim and at the sides, hands away from the face. "
    "No fur, hair or wig around fraug's head, and no hood unless a trait rule below asks for "
    "one: the frog head's whole outline shows. A figure's hood or costume head becomes "
    "patches of its color on "
    "fraug's head and body, or simply fraug's green. Traits ending in Head are the figure's "
    "face, not a hat: fraug's face replaces it, and it shows only as a small token on top of "
    "the head (a smooth cap, patch or prop in its color or pattern), never a badge or icon "
    "printed with a face. No animal face, muzzle, "
    "snout patch, mouth, mask or visor on or over fraug's face; the whole face from the eyes "
    "down stays fraug's green clay, unless a trait rule below gives fraug another skin color. "
    "Background: copy the figure's photo backdrop exactly, a plain flat wall of its color, "
    "bright and evenly lit like the figure's photo. Never black or dark, no fog, no fuzzy "
    "glow or halo of light around the character, no vignette, no rim light; the edges of the "
    "character stay crisp against the backdrop."
)

TRAITS = {
    "Snorkel": "The orange snorkel mask sits on fraug's forehead or over the eyes with solid "
    "black lenses; fraug's eyes stay on top of the head, never visible through the mask.",
    "Alien Head": "Alien Head shows as two thin antennae with round ball tips standing on top "
    "of fraug's head, in the costume's color. Nothing else of the alien: no alien-face badge, "
    "icon or print, no cap, no chrome or glass helmet or bubble, no extra eyes.",
    "White Head": "White Head turns fraug's whole skin, head, face, hands and body, into "
    "smooth white clay, and this wins over any body color trait. A crest of a few short "
    "rounded white clay spikes on top of the head is welcome. Still fraug's shape: wide flat "
    "frog head, big eyes on top, long flat mouth.",
    "Dizzy Eyes": "Fraug's own big round white eyes, each with a bright swirl for a pupil: a "
    "magenta spiral with a yellow center. No extra eyes and no glasses over them.",
    "Angry Eyes": "Fraug's own round white eyes, each with a heavy slanted clay brow above it; "
    "no squinting or X eyes.",
    "Black Body": "Black Body turns fraug's whole skin, head, face and hands, into smooth matte "
    "black clay. Still fraug's shape: wide flat frog head, big white eyes on top, long flat "
    "mouth; the eyes stay white so they pop against the black. If the figure also has a "
    "plain color head trait (White Head, Mango Head and so on), that color wins.",
    "Grey Body": "Grey clay patches over fraug's green body; the face and chest stay green.",
    "Clown Head": "Green curly clown-hair tufts at the sides of fraug's head; no clown nose.",
    "Cheese Head": "A yellow cheese-wedge hat with holes sits on top of fraug's head; the face "
    "stays green.",
    "Fly Tongue": "A small black fly held at the corner of fraug's flat mouth; no teeth.",
    "Platypus Tail": "The tail shows behind fraug's shoulder, in proportion.",
    "Shark": "Shark wears a shark hoodie, done right: a smooth grey clay hood shaped like a "
    "shark's head, with a dorsal fin on top and small side fins, wrapping the top and sides of "
    "fraug's head. Fraug's whole green face is open in front (wide flat face, long flat mouth) "
    "and fraug's big white eyes sit on top of the hood. No shark teeth, jaws, gills or shark "
    "eyes on the hood; never fur or hair.",
    "World Head": "World Head turns fraug's skin into a globe: fraug's head, face and hands are "
    "grey clay with blue ocean and green continent patches, like a world map wrapped over "
    "fraug. Still fraug's shape: wide flat frog head, big white eyes on top, long flat mouth. "
    "No globe helmet, no globe face or mask, no hood.",
    "Dino": "Dino keeps fraug green and adds the dinosaur: a row of rounded dorsal spikes in "
    "the costume's color running from the top of fraug's head down the back of the neck and "
    "back, a few spots of that color on the arms, and the dino tail behind. No hood, no dino "
    "mask or snout; fraug's frog head, big white eyes and long flat mouth stay as they are.",
    "Kong": "Kong turns fraug into a brown monkey-fraug: fraug's whole skin, head and body, is "
    "smooth brown clay in the costume's brown, with a lighter tan mouth area and a few tan "
    "patches on the chest and arms, and two small round monkey ears (tan inside) at the sides "
    "of the head. It is still fraug's shape: wide flat frog "
    "head, big white eyes on top, long flat frog mouth. No hood, fur, hair or wig around the "
    "head, and no gorilla face, muzzle or snout. Keep the figure's horns, headwear, eyewear and "
    "clothing.",
    "Black Cat Head": "Black Cat Head is the figure's face, not headwear: fraug's green frog "
    "face replaces it completely. No black on fraug's face, no dark face left inside the hood "
    "opening, no cat face, nose, whiskers or muzzle. Two small pointed black cat ears on top "
    "of the head are allowed; keep the headwear the figure wears.",
    "Orange Cat Head": "Orange Cat Head is the figure's face, not headwear: fraug's green frog "
    "face replaces it completely. No orange patches or whisker marks on fraug's face and no "
    "cat face anywhere. Two small pointed orange cat ears on top of the head are allowed; "
    "keep the headwear the figure wears.",
    "Green Octopus Head": "Green Octopus Head is the figure's face, not headwear: fraug's green "
    "frog face with short green tentacles hanging from the top and sides of the head like "
    "dreadlocks, from the cheeks and jaw like a beard, or both. Never over the eyes; the face "
    "stays uncovered. Keep the figure's own headwear.",
    "Purple Octopus Head": "Fraug's frog face with short purple tentacles, dotted with small "
    "lighter suction-cup rings, hanging from the top and sides of the head like dreadlocks, "
    "from the cheeks and jaw like a beard, or both. Never over the eyes; the face stays "
    "uncovered and keeps fraug's skin color.",
    "Brown Dog Head": "Floppy brown dog ears hanging at the sides of fraug's head are allowed; "
    "no dog face, muzzle or nose; the face stays green.",
    "White/Black Dog Head": "Floppy black dog ears hanging at the sides of fraug's head are "
    "allowed; no dog face, muzzle or nose; the face stays green.",
    "Bear Head": "The bear is the figure's face: fraug's green face replaces it. No bear "
    "ears, face, muzzle or snout; at most a small smooth brown cap on top of the head.",
    "Red Space Sword Tail": "The tail shows behind fraug's shoulder, in proportion.",
}

# Plain color heads recolor the whole fraug (owner, 2026-12-10, from the White Head pick):
# head, face, hands and body in that clay, winning over any body color trait.
SKIN_COLOR_HEADS = {
    "Cream Head": "cream",
    "Pale Head": "pale pinkish beige",
    "Tan Head": "tan",
    "Light Brown Head": "light brown",
    "Brown Head": "brown",
    "Dark Brown Head": "dark brown",
    "Chocolate Head": "chocolate brown",
    "Mango Head": "mango orange",
    "Yellow Head": "yellow",
    "Black Head": "glossy black",
}
for _trait, _color in SKIN_COLOR_HEADS.items():
    TRAITS[_trait] = (
        f"{_trait} turns fraug's whole skin, head, face, hands and body, into smooth {_color} "
        "clay, and this wins over any body color trait. Still fraug's shape: wide flat frog "
        "head, big white eyes on top, long flat mouth. No hood, cap, hair or mask in that color."
    )

# Traits the review history shows needing redos most (pilot weighting).
TROUBLE = tuple(TRAITS)


# Dropped by name too: fraug has no ears to hang one from.
DROPPED_TRAITS = ("Earring",)


def _dropped(trait: str) -> bool:
    """Whole words only: "Bear Head", "Heart Eyes" and "Tear" are kept, "Ear Tag" is not."""
    words = set(re.findall(r"[a-z]+", trait.lower()))
    banned = set(DROPPED_TRAIT_WORDS) | {w + "s" for w in DROPPED_TRAIT_WORDS} | {"teeth"}
    return trait in DROPPED_TRAITS or bool(words & banned)


def kept_traits(traits: list[str]) -> list[str]:
    return [t for t in traits if not _dropped(t)]


def trait_rules(traits: list[str]) -> list[str]:
    return [TRAITS[t] for t in traits if t in TRAITS]


# Rat ears are allowed, but the owner wants variety, so each NFT gets one look, picked from its
# fingerprint: stable across redos (a note can still override it), mixed across the collection.
RAT_EARS = (
    "This fraug has no ears at all.",
    "Two small rounded rat ears in the costume's color sit on top of fraug's head, behind the "
    "eyes.",
    "Two big round rat ears in the costume's colors and pattern stand at the top sides of "
    "fraug's head, like the figure's own.",
)


def variant_rules(traits: list[str], seed: str) -> list[str]:
    """Per-NFT choices where the owner wants variety rather than one fixed look."""
    import hashlib

    if "Rat" not in traits or not seed:
        return []
    pick = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(RAT_EARS)
    return [RAT_EARS[pick]]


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
