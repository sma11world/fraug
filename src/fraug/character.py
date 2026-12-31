"""The character as data: everything that makes the character itself lives in character/.

The engine reads one Character and knows nothing else about who it draws.
`fraug check-character` says what is wrong with one.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import string
import tomllib
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

import tomli_w

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = ROOT / "character"


class CharacterError(ValueError):
    """character/ can't be used. problems lists every one found, as 'file: key: what'."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


# Character-neutral defaults, used when prompts.toml leaves a template out. This is how meme
# mode and refine work for every character. They are filled from the character's name and
# description.
DEFAULT_MEME = (
    "Image 1 is a meme. {refs} {name}: {description}. Recreate image 1 with every person or "
    "character replaced by {name}. Each copy takes the pose, gesture, expression, clothing and "
    "position of the one it replaces. Keep everything else in image 1 the same: framing, "
    "background, objects, lighting, and any text or captions, letter for letter."
)
DEFAULT_MEME_CHOSEN = (
    "Image 1 is a meme. {refs} the {name} to use: one specific {description}. Recreate image 1 "
    "with every person or character replaced by this exact {name}. Every copy keeps its exact "
    "colors, markings, accessories and other features from the reference, and takes the pose, "
    "gesture, expression and position of the one it replaces. Keep everything else in image 1 "
    "the same: framing, background, objects, lighting, and any text or captions, letter for "
    "letter."
)
DEFAULT_REFINE = (
    "Image 1 is a finished profile picture of {name}, {description}. Keep everything in it "
    "exactly as it is: the character's design, face, pose, colors, texture, the framing, the "
    "lighting and the background. Change only this: {note}"
)


@dataclass(frozen=True)
class Templates:
    pfp: str
    meme: str
    meme_chosen: str
    refine: str


@dataclass(frozen=True)
class Variant:
    """Per-pfp variety: when a pfp has `when_trait`, one option, picked by a stable hash."""

    when_trait: str
    options: tuple[str, ...]


@dataclass(frozen=True)
class Source:
    """Where the collection lives, as checked on-chain when it was added."""

    chain: str
    assets: int
    added: str  # YYYY-MM-DD


@dataclass(frozen=True)
class CollectionRules:
    slug: str
    policy: str
    figure: str
    traits: Mapping[str, str]
    dropped_words: tuple[str, ...]
    dropped_traits: tuple[str, ...]
    variants: tuple[Variant, ...]
    source: Source | None  # None only for NO_COLLECTION

    def dropped(self, trait: str) -> bool:
        """Whole words only: "Bear Head", "Heart Eyes" and "Tear" are kept, "Ear Tag" is not."""
        words = set(re.findall(r"[a-z]+", trait.lower()))
        banned = set(self.dropped_words) | {w + "s" for w in self.dropped_words}
        return trait in self.dropped_traits or bool(words & banned)

    def kept_traits(self, traits: Sequence[str]) -> list[str]:
        return [t for t in traits if not self.dropped(t)]

    def trait_rules(self, traits: Sequence[str]) -> list[str]:
        return [self.traits[t] for t in traits if t in self.traits]

    def variant_rules(self, traits: Sequence[str], seed: str) -> list[str]:
        """Stable across redos of one pfp (same seed), mixed across the collection."""
        if not seed:
            return []
        digest = int(hashlib.sha256(seed.encode()).hexdigest(), 16)
        return [v.options[digest % len(v.options)] for v in self.variants if v.when_trait in traits]


# The rules of a character with no pfp collection: none. Its own general rules still apply.
NO_COLLECTION = CollectionRules(
    slug="",
    policy="",
    figure="a character from an NFT collection",
    traits=MappingProxyType({}),
    dropped_words=(),
    dropped_traits=(),
    variants=(),
    source=None,
)


@dataclass(frozen=True)
class Reason:
    """A review chip: its label on the page, and the fix it adds to the redo ("" = the note
    the user types)."""

    label: str
    fix: str


@dataclass(frozen=True)
class QuickNote:
    """A one-click redo note on the review page."""

    label: str
    text: str


@dataclass(frozen=True)
class SkillWords:
    """The chat skill made from this character: its name and the character's own parts of it."""

    folder: Path  # skill/, whose files are all optional
    name: str  # e.g. "fraug-skin"
    home: str = ""  # where it's published; "" if it isn't

    def _file(self, name: str) -> Path | None:
        path = self.folder / name
        return path if path.is_file() else None

    @property
    def about(self) -> Path | None:
        """For the skill's README."""
        return self._file("about.md")

    @property
    def reviewing(self) -> Path | None:
        """What to check on this character."""
        return self._file("reviewing.md")

    @property
    def history(self) -> Path | None:
        """How its rules were learned."""
        return self._file("history.md")

    @property
    def examples(self) -> tuple[Path, ...]:
        """<key>-bad.webp and <key>-good.webp: the same pfp, rejected then approved."""
        return tuple(sorted((self.folder / "examples").glob("*.webp")))


@dataclass(frozen=True)
class Character:
    root: Path
    name: str
    description: str
    references: tuple[Path, ...]
    templates: Templates
    general: str
    reasons: Mapping[str, Reason]
    collections: Mapping[str, CollectionRules]
    default_collection: str  # "" when there are no collections
    note_example: str = ""
    plain: str = ""  # e.g. "original green fraug": what memes use until a look is chosen
    accent: str = ""  # the page's colour, "#rrggbb"; "" for the page's neutral default
    home: str = ""  # where SKINs are shared; "" leaves that line out
    quick_notes: tuple[QuickNote, ...] = ()
    article: str = "a"  # "a" fox, "an" owl
    plural: str = ""  # e.g. "foxes"
    skill: SkillWords | None = None

    @property
    def one(self) -> str:
        """ "a fox", "an owl": the name as one of its kind."""
        return f"{self.article} {self.name}"

    @property
    def collection(self) -> CollectionRules:
        """The default collection's rules, or NO_COLLECTION."""
        return self.collections.get(self.default_collection, NO_COLLECTION)


SCHEMA = 1
NAMING = ("fingerprint-only",)
CHAINS = ("cardano",)
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
PLACEHOLDERS = {
    "pfp": {"base", "last", "figure"},
    "meme": {"refs", "name", "description"},
    "meme_chosen": {"refs", "name", "description"},
    "refine": {"note", "name", "description"},
}

# Each file's keys: name -> (type, required). Anything else is refused (it's probably a typo).
_CHARACTER_KEYS = {
    "schema": (int, True),
    "name": (str, True),
    "description": (str, True),
    "references": (list, True),
    "naming": (str, True),
    "default_collection": (str, False),  # needed once there are collections
    "note_example": (str, False),
    "article": (str, False),
    "plural": (str, False),
    "plain": (str, False),
    "accent": (str, False),
    "home": (str, False),
    "quick_notes": (list, False),
    "skill": (dict, False),
}
_SKILL_KEYS = {"name": (str, False), "home": (str, False)}
SKILL_FILES = ("about.md", "reviewing.md", "history.md")
_REASON_KEYS = {"label": (str, True), "fix": (str, True)}
_QUICK_NOTE_KEYS = {"label": (str, True), "text": (str, True)}
_PROMPT_KEYS = {name: (str, name == "pfp") for name in PLACEHOLDERS}
_RULES_KEYS = {"general": (str, True), "reasons": (dict, False)}
_COLLECTION_KEYS = {
    "policy": (str, True),
    "figure": (str, True),
    "dropped_words": (list, False),
    "dropped_traits": (list, False),
    "traits": (dict, False),
    "variants": (list, False),
    "source": (dict, True),
}
_SOURCE_KEYS = {"chain": (str, True), "assets": (int, True), "added": (str, True)}
_GUIDE_KEYS = {
    "category": (str, False),
    "good": (str, False),
    "bad": (str, False),
    "refs": (list, False),
    "by": (str, False),
}
_VARIANT_KEYS = {"when_trait": (str, True), "options": (list, True)}


def _read(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


class _Checker:
    """Collects every problem instead of stopping at the first."""

    def __init__(self, root: Path):
        self.root = root
        self.problems: list[str] = []

    def add(self, file: str, key: str, what: str) -> None:
        self.problems.append(f"{file}: {key}: {what}" if key else f"{file}: {what}")

    def read(self, rel: str) -> dict | None:
        path = self.root / rel
        if not path.is_file():
            self.add(rel, "", "missing")
            return None
        try:
            return _read(path)
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            self.add(rel, "", f"not valid TOML: {error}")
            return None

    def keys(
        self, rel: str, data: dict, spec: dict[str, tuple[type, bool]], where: str = ""
    ) -> None:
        for key in data:
            if key not in spec:
                self.add(rel, where + key, "unknown key")
        for key, (kind, required) in spec.items():
            if key not in data:
                if required:
                    self.add(rel, where + key, "missing")
            elif not isinstance(data[key], kind) or (kind is int and isinstance(data[key], bool)):
                self.add(rel, where + key, f"must be {_KIND[kind]}")

    def strings(self, rel: str, key: str, value: Any) -> list[str]:
        """value as a list of strings, or [] after reporting it."""
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            return value
        self.add(rel, key, "must be a list of strings")
        return []

    def table(self, rel: str, key: str, value: Any) -> dict[str, str]:
        if isinstance(value, dict) and all(isinstance(v, str) for v in value.values()):
            return value
        self.add(rel, key, "every entry must be a string")
        return {}


_KIND = {int: "a number", str: "a string", list: "a list", dict: "a table"}


def _check_template(c: _Checker, name: str, text: str) -> None:
    try:
        fields = {f for _, f, _, _ in string.Formatter().parse(text) if f is not None}
    except ValueError as error:
        c.add("prompts.toml", name, f"broken placeholder: {error}")
        return
    for field in sorted(fields - PLACEHOLDERS[name]):
        allowed = ", ".join("{" + p + "}" for p in sorted(PLACEHOLDERS[name]))
        c.add("prompts.toml", name, f"unknown placeholder {{{field}}}; allowed: {allowed}")


def _check_collection(c: _Checker, folder: Path, policies: dict[str, str]) -> None:
    rel = f"collections/{folder.name}/collection.toml"
    data = c.read(rel)
    if data is not None:
        _check_collection_data(c, rel, folder.name, data, policies)


def _check_collection_data(
    c: _Checker, rel: str, slug: str, data: dict, policies: dict[str, str]
) -> None:
    c.keys(rel, data, _COLLECTION_KEYS)
    policy = data.get("policy")
    if isinstance(policy, str):
        if not re.fullmatch(r"[0-9a-f]{56}", policy):
            c.add(rel, "policy", "must be 56 lowercase hex characters")
        elif slug != policy[:8]:
            c.add(rel, "policy", f"folder must be named {policy[:8]} (its first 8 characters)")
        if policy in policies:
            c.add(rel, "policy", f"also used by collections/{policies[policy]}")
        policies.setdefault(policy, slug)
    words = c.strings(rel, "dropped_words", data.get("dropped_words", []))
    names = c.strings(rel, "dropped_traits", data.get("dropped_traits", []))
    traits = c.table(rel, "traits", data.get("traits", {}))
    probe = CollectionRules(slug, "", "", {}, tuple(words), tuple(names), (), None)
    for trait in traits:
        if probe.dropped(trait):
            c.add(rel, f"traits.{trait}", "this trait is dropped, so its rule is never sent")
    variants = data.get("variants", [])
    for n, variant in enumerate(variants if isinstance(variants, list) else []):
        where = f"variants[{n}]."
        if not isinstance(variant, dict):
            c.add(rel, f"variants[{n}]", "must be a table")
            continue
        c.keys(rel, variant, _VARIANT_KEYS, where)
        options = c.strings(rel, where + "options", variant.get("options", []))
        if "options" in variant and len(options) < 2:
            c.add(rel, where + "options", "needs at least two options")
    source = data.get("source")
    if isinstance(source, dict):
        c.keys(rel, source, _SOURCE_KEYS, "source.")
        if isinstance(source.get("chain"), str) and source["chain"] not in CHAINS:
            c.add(rel, "source.chain", f"must be one of: {', '.join(CHAINS)}")
        assets = source.get("assets")
        if isinstance(assets, int) and not isinstance(assets, bool) and assets < 1:
            c.add(rel, "source.assets", "must be at least 1")
        if isinstance(source.get("added"), str):
            try:
                date.fromisoformat(source["added"])
            except ValueError:
                c.add(rel, "source.added", "must be a date, YYYY-MM-DD")


def check_guide(data: Any, rel: str) -> list[str]:
    """What is wrong with a trait guide (collections/<slug>/trait-guide.json)."""
    c = _Checker(Path())
    if not isinstance(data, dict) or not isinstance(data.get("traits"), dict):
        c.add(rel, "traits", "must be a table of traits")
        return c.problems
    for key in data:
        if key != "traits":
            c.add(rel, key, "unknown key")
    for trait, entry in data["traits"].items():
        where = f"traits.{trait}"
        if not isinstance(entry, dict):
            c.add(rel, where, "must be a table")
            continue
        c.keys(rel, entry, _GUIDE_KEYS, where + ".")
        for ref in c.strings(rel, where + ".refs", entry.get("refs", [])):
            if not re.fullmatch(r"asset1[a-z0-9]+", ref):
                c.add(rel, where + ".refs", f"{ref!r} isn't an asset1… fingerprint")
    return c.problems


def _check_guide_file(c: _Checker, folder: Path) -> None:
    path = folder / "trait-guide.json"
    if not path.is_file():
        return
    rel = f"collections/{folder.name}/{path.name}"
    try:
        data = json.loads(path.read_text())
    except ValueError as error:
        c.add(rel, "", f"not valid JSON: {error}")
        return
    c.problems += check_guide(data, rel)


def traits_file(root: Path, slug: str) -> Path:
    """Traits written by hand, for a collection whose metadata has none."""
    return Path(root) / "collections" / slug / "traits.json"


def _check_traits_file(c: _Checker, folder: Path) -> None:
    path = traits_file(c.root, folder.name)
    if not path.is_file():
        return
    rel = f"collections/{folder.name}/{path.name}"
    try:
        data = json.loads(path.read_text())
    except ValueError as error:
        c.add(rel, "", f"not valid JSON: {error}")
        return
    if not isinstance(data, dict):
        c.add(rel, "", "must be a table: fingerprint -> list of traits")
        return
    for fingerprint, traits in data.items():
        if not re.fullmatch(r"asset1[a-z0-9]+", fingerprint):
            c.add(rel, fingerprint, "isn't an asset1… fingerprint")
        if not all(t.strip() for t in c.strings(rel, fingerprint, traits)):
            c.add(rel, fingerprint, "has an empty trait")


def hand_traits(root: Path, slug: str, fingerprint: str) -> list[str]:
    """The traits written by hand for one pfp, or []."""
    path = traits_file(root, slug)
    return json.loads(path.read_text()).get(fingerprint, []) if path.is_file() else []


def article_for(name: str) -> str:
    """By its first letter. character.toml's `article` is for names that sound otherwise
    ("a unicorn", "an X-ray fish")."""
    return "an" if name[:1].lower() in tuple("aeiou") else "a"


def plural_of(name: str) -> str:
    """The regular plural. character.toml's `plural` is for the others ("wolves")."""
    if re.search(r"(s|x|z|ch|sh)$", name, re.I):
        return name + "es"
    if re.search(r"[^aeiou]y$", name, re.I):
        return name[:-1] + "ies"
    return name + "s"


def skill_name(name: str) -> str:
    """The default name of a character's skill: "Robo Cat" -> "robo-cat-skin"."""
    plain = unicodedata.normalize("NFKD", name.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))  # "Zoé" -> "zoe"
    return "-".join(re.findall(r"[a-z0-9]+", plain) + ["skin"])


def _check_skill(c: _Checker, meta: dict) -> None:
    """[skill], and the files in skill/ (a misspelled one would be left out without a word)."""
    table = meta.get("skill", {})
    table = table if isinstance(table, dict) else {}
    c.keys("character.toml", table, _SKILL_KEYS, "skill.")
    name = table.get("name", skill_name(str(meta.get("name", ""))))
    # The limits every skill has: https://agentskills.io/specification
    if isinstance(name, str) and not (
        re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) and len(name) <= 64
    ):
        c.add("character.toml", "skill.name", "use up to 64 of a-z, 0-9 and single hyphens")
    home = table.get("home")
    if isinstance(home, str) and not re.match(r"https?://\S+$", home):
        c.add("character.toml", "skill.home", "must be an http(s) link")
    folder = c.root / "skill"
    for path in sorted(p for p in folder.glob("*") if not p.name.startswith(".")):
        if path.name not in (*SKILL_FILES, "examples"):
            c.add(f"skill/{path.name}", "file", f"not one of {', '.join(SKILL_FILES)}, examples/")
    names = {p.name for p in (folder / "examples").glob("*") if not p.name.startswith(".")}
    for name in sorted(names):
        match = re.fullmatch(r"(.+)-(bad|good)\.webp", name)
        if not match:
            c.add(f"skill/examples/{name}", "file", "must be <key>-bad.webp or <key>-good.webp")
        elif (pair := f"{match[1]}-{'good' if match[2] == 'bad' else 'bad'}.webp") not in names:
            c.add(f"skill/examples/{name}", "file", f"its pair {pair} is missing")


def _collection_folders(root: Path) -> list[Path]:
    """A folder is a collection once it has its collection.toml, which is written last. One
    without (an add that stopped halfway) is ignored here; check-gallery points it out."""
    return sorted(p.parent for p in (root / "collections").glob("*/collection.toml"))


def check_character(root: Path = DEFAULT_DIR) -> list[str]:
    """Every problem as 'file: key: what is wrong'; empty means valid."""
    root = Path(root)
    c = _Checker(root)
    meta = c.read("character.toml")
    if meta is not None:
        c.keys("character.toml", meta, _CHARACTER_KEYS)
        if "schema" in meta and meta["schema"] != SCHEMA:
            c.add(
                "character.toml",
                "schema",
                f"unknown version {meta['schema']!r}; this fraug reads {SCHEMA}",
            )
        if "naming" in meta and meta["naming"] not in NAMING:
            c.add("character.toml", "naming", f"must be one of: {', '.join(NAMING)}")
        accent = meta.get("accent")
        if isinstance(accent, str) and not re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            c.add("character.toml", "accent", 'must be a colour like "#3a6ea5"')
        if meta.get("article", "a") not in ("a", "an"):
            c.add("character.toml", "article", 'must be "a" or "an"')
        home = meta.get("home")
        if isinstance(home, str) and not re.match(r"https?://\S+$", home):
            c.add("character.toml", "home", "must be an http(s) link")
        notes = meta.get("quick_notes", [])
        for n, note in enumerate(notes if isinstance(notes, list) else []):
            if not isinstance(note, dict):
                c.add("character.toml", f"quick_notes[{n}]", "must be a table")
                continue
            c.keys("character.toml", note, _QUICK_NOTE_KEYS, f"quick_notes[{n}].")
        _check_skill(c, meta)
        refs = c.strings("character.toml", "references", meta.get("references", []))
        if "references" in meta and isinstance(meta["references"], list) and not meta["references"]:
            c.add("character.toml", "references", "needs at least one image")
        for ref in refs:
            path = (root / ref).resolve()
            if not path.is_relative_to(root.resolve()):
                c.add("character.toml", "references", f"{ref} is outside the character folder")
            elif path.suffix.lower() not in IMAGE_SUFFIXES:
                c.add("character.toml", "references", f"{ref} is not a PNG, JPEG or WebP")
            elif not path.is_file():
                c.add("character.toml", "references", f"{ref} does not exist")
    prompts = c.read("prompts.toml")
    if prompts is not None:
        c.keys("prompts.toml", prompts, _PROMPT_KEYS)
        for name in PLACEHOLDERS:
            if isinstance(prompts.get(name), str):
                _check_template(c, name, prompts[name])
    rules = c.read("rules.toml")
    if rules is not None:
        c.keys("rules.toml", rules, _RULES_KEYS)
        reasons = rules.get("reasons", {})
        for key, reason in (reasons if isinstance(reasons, dict) else {}).items():
            if not isinstance(reason, dict):
                c.add("rules.toml", f"reasons.{key}", "must be a table with label and fix")
                continue
            c.keys("rules.toml", reason, _REASON_KEYS, f"reasons.{key}.")
    policies: dict[str, str] = {}
    folders = _collection_folders(root)
    for folder in folders:
        _check_collection(c, folder, policies)
        _check_guide_file(c, folder)
        _check_traits_file(c, folder)
    default = (meta or {}).get("default_collection")
    if isinstance(default, str) and default not in {f.name for f in folders}:
        c.add("character.toml", "default_collection", f"no collection folder collections/{default}")
    elif default is None and folders and meta is not None:
        names = ", ".join(f.name for f in folders)
        c.add("character.toml", "default_collection", f"missing: say which one it is: {names}")
    return c.problems


def _collection(folder: Path) -> CollectionRules:
    data = _read(folder / "collection.toml")
    return CollectionRules(
        slug=folder.name,
        policy=data["policy"],
        figure=data["figure"],
        traits=MappingProxyType(dict(data.get("traits", {}))),
        dropped_words=tuple(data.get("dropped_words", ())),
        dropped_traits=tuple(data.get("dropped_traits", ())),
        variants=tuple(
            Variant(when_trait=v["when_trait"], options=tuple(v["options"]))
            for v in data.get("variants", ())
        ),
        source=Source(**data["source"]),
    )


def load_character(root: Path = DEFAULT_DIR) -> Character:
    """Read character/. Raises CharacterError listing every problem found."""
    root = Path(root)
    problems = check_character(root)
    if problems:
        raise CharacterError(problems)
    meta = _read(root / "character.toml")
    prompts = _read(root / "prompts.toml")
    rules = _read(root / "rules.toml")
    folders = _collection_folders(root)
    skill = meta.get("skill", {})
    return Character(
        root=root,
        name=meta["name"],
        description=meta["description"],
        references=tuple(root / ref for ref in meta["references"]),
        templates=Templates(
            pfp=prompts["pfp"],
            meme=prompts.get("meme", DEFAULT_MEME),
            meme_chosen=prompts.get("meme_chosen", DEFAULT_MEME_CHOSEN),
            refine=prompts.get("refine", DEFAULT_REFINE),
        ),
        general=rules["general"],
        reasons=MappingProxyType(
            {k: Reason(r["label"], r["fix"]) for k, r in rules.get("reasons", {}).items()}
        ),
        collections=MappingProxyType({f.name: _collection(f) for f in folders}),
        default_collection=meta.get("default_collection", ""),
        note_example=meta.get("note_example", ""),
        plain=meta.get("plain", f"original {meta['name']}"),
        accent=meta.get("accent", ""),
        home=meta.get("home", ""),
        article=meta.get("article", article_for(meta["name"])),
        plural=meta.get("plural", plural_of(meta["name"])),
        quick_notes=tuple(QuickNote(q["label"], q["text"]) for q in meta.get("quick_notes", ())),
        skill=SkillWords(
            folder=root / "skill",
            name=skill.get("name", skill_name(meta["name"])),
            home=skill.get("home", ""),
        ),
    )


def pack_stamp(root: Path) -> tuple:
    """Changes whenever one of the pack's files does (path, time and size; nothing is read)."""
    root = Path(root)
    stats = ((p, p.stat()) for p in sorted(root.rglob("*.toml")))
    return tuple((p.relative_to(root).as_posix(), s.st_mtime_ns, s.st_size) for p, s in stats)


def collection_data(rules: CollectionRules) -> dict:
    """The collection as collection.toml holds it."""
    return {
        "policy": rules.policy,
        "figure": rules.figure,
        "dropped_words": list(rules.dropped_words),
        "dropped_traits": list(rules.dropped_traits),
        "traits": dict(rules.traits),
        "variants": [
            {"when_trait": v.when_trait, "options": list(v.options)} for v in rules.variants
        ],
        "source": {
            "chain": rules.source.chain,
            "assets": rules.source.assets,
            "added": rules.source.added,
        },
    }


def save_collection(root: Path, rules: CollectionRules) -> Path:
    """Validate, then write collections/<slug>/collection.toml atomically.

    The file is rewritten whole: its data is kept, its comments are not (notes about a rule
    belong in the rule's own text). Raises CharacterError, writing nothing, if it isn't valid.
    """
    root = Path(root)
    rel = f"collections/{rules.slug}/collection.toml"
    c = _Checker(root)
    others = {}
    for folder in _collection_folders(root):
        if folder.name != rules.slug and (folder / "collection.toml").is_file():
            others.setdefault(_read(folder / "collection.toml").get("policy"), folder.name)
    data = collection_data(rules)
    _check_collection_data(c, rel, rules.slug, data, others)
    if c.problems:
        raise CharacterError(c.problems)
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".toml.tmp")
    temporary.write_text(tomli_w.dumps(data))
    os.replace(temporary, path)
    return path


def set_default_collection(root: Path, slug: str) -> None:
    """Write default_collection into a character.toml that has none. One line is added; the
    rest of the file, comments included, stays as it is."""
    path = Path(root) / "character.toml"
    lines = path.read_text().splitlines(keepends=True)
    tables = (n for n, line in enumerate(lines) if line.lstrip().startswith("["))
    at = next(tables, len(lines))  # a key must come before the first [table]
    while 0 < at < len(lines) and lines[at - 1].startswith("#"):
        at -= 1  # and before the comment about that table
    while at and not lines[at - 1].strip():
        at -= 1
    if at and not lines[at - 1].endswith("\n"):
        lines[at - 1] += "\n"
    text = "".join([*lines[:at], f'default_collection = "{slug}"\n', *lines[at:]])
    if tomllib.loads(text) != {**_read(path), "default_collection": slug}:
        what = f'add default_collection = "{slug}" yourself, above the first [table]'
        raise CharacterError([f"character.toml: {what}"])
    temporary = path.with_suffix(".toml.tmp")
    temporary.write_text(text)
    os.replace(temporary, path)


@cache
def load_default() -> Character:
    """The repo's character, loaded once."""
    return load_character(DEFAULT_DIR)
