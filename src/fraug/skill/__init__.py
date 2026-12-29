"""The chat skill made from character/: what people install so Claude can make them a picture.

build() returns every file of the skill and writes nothing. The words come from two places:
templates/ (the same for every character) and character/ (everything about this one).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from fraug.character import Character
from fraug.skill.rules import rules_markdown

TEMPLATES = Path(__file__).parent / "templates"
HISTORY_NOTE = (
    "> **History, not the rules.** This is how the house style was learned; some early rules were\n"
    "> later replaced. The rules in force are in `rules.md`.\n\n"
)
DESCRIPTION_MAX = 1024  # https://agentskills.io/specification
# One part with no other part inside it.
_PART = re.compile(r"<!-- if (\w+) -->\n((?:(?!<!-- if ).)*?)<!-- end -->\n", re.DOTALL)


def build(character: Character) -> dict[str, bytes]:
    """Every file of the skill, by path. Reads only character/ and the templates."""
    words = character.skill
    values = _values(character)
    parts = {
        "home": character.home,
        "note": character.note_example,
        "quick": character.quick_notes,
        "about": words.about,
        "checks": words.reviewing,
        "history": words.history,
        "examples": words.examples,
        "published": words.home,
        "unshared": not character.home,
        "collection": character.collections,
        "no_collection": not character.collections,
        "unpublished": not words.home,
    }
    texts = {
        f"references/{path.name}" if path.stem.islower() else path.name: fill(
            path.read_text(), values, parts
        )
        for path in sorted(TEMPLATES.glob("*.md"))
    }
    texts["references/rules.md"] = rules_markdown(character)
    if words.history:
        texts["references/history.md"] = HISTORY_NOTE + words.history.read_text()
    files = {name: text.encode() for name, text in texts.items()}
    for path in character.references:
        files[f"assets/{path.name}"] = path.read_bytes()
    for path in words.examples:
        files[f"assets/examples/{path.name}"] = path.read_bytes()
    return dict(sorted(files.items()))


def fill(template: str, values: dict[str, str], parts: dict[str, object]) -> str:
    """The template with its {placeholders} filled in, as in prompts.toml: an unknown one is a
    KeyError. Lines between <!-- if x --> and <!-- end --> stay only if the character has x;
    one such part can hold another."""
    kept, found = template, 1
    while found:
        kept, found = _PART.subn(lambda m: m[2] if parts[m[1]] else "", kept)
    text = kept.format_map(values)
    head = re.match(r"---\nname: .*\ndescription: (.*)\n", text)
    if head:  # quoted, so any character's description is valid YAML
        if len(head[1]) > DESCRIPTION_MAX:
            raise ValueError(
                f"The skill's description has {len(head[1])} characters; a skill may have "
                f"{DESCRIPTION_MAX}. Shorten description in character.toml."
            )
        quoted = json.dumps(head[1], ensure_ascii=False)
        text = text[: head.start(1)] + quoted + text[head.end(1) :]
    return text


# Short phrases that depend on having an NFT collection. A fingerprint is looked up in a
# collection's list; without one only a full unit hex names an NFT, and nothing is shared.
_WITH_COLLECTION = {
    "nft_id": "an asset1 fingerprint or unit hex",
    "asset": "asset1…",
    "ask_about": "review or share SKINs, teach it a trait or a collection,",
    "changing": "Sharing and teaching",
}
_WITHOUT_COLLECTION = {
    "nft_id": "its full unit hex",
    "asset": "<unit hex>",
    "ask_about": "review SKINs, change its rules,",
    "changing": "Changing the rules",
}


def _values(character: Character) -> dict[str, str]:
    words = character.skill

    def read(path: Path | None) -> str:
        return path.read_text().strip() if path else ""

    return {
        **(_WITH_COLLECTION if character.collections else _WITHOUT_COLLECTION),
        "name": character.name,
        "a_name": character.one,
        "A_name": character.one[0].upper() + character.one[1:],
        "names": character.plural,
        "description": " ".join(character.description.split()),
        "plain": character.plain,
        "note": character.note_example,
        "home": character.home,
        "skill": words.name,
        "skill_home": words.home,
        "picture": character.references[0].name,
        "chips": ", ".join(f"`{key}` ({r.label})" for key, r in character.reasons.items()),
        "quick": ", ".join(f"**{note.label}**" for note in character.quick_notes),
        "about": read(words.about),
        "checks": read(words.reviewing),
    }
