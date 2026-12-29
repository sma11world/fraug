"""references/rules.md: the character's rules, copied word for word from character/."""

from __future__ import annotations

from fraug.character import Character, CollectionRules
from fraug.engine.prompts import build_mutation_prompt


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", "<br>")


def _table(head: tuple[str, str], rows) -> list[str]:
    lines = [f"| {head[0]} | {head[1]} |", "|---|---|"]
    return [*lines, *(f"| {_cell(a)} | {_cell(b)} |" for a, b in rows), ""]


def _collection(slug: str, rules: CollectionRules) -> list[str]:
    lines = [f"## Collection `{slug}`", "", f"Policy `{rules.policy}`.", ""]
    if rules.dropped_words:
        words = ", ".join(f"`{word}`" for word in rules.dropped_words)
        lines += [f"Traits whose name contains one of these words are never drawn: {words}.", ""]
    if rules.dropped_traits:
        names = ", ".join(f"`{trait}`" for trait in rules.dropped_traits)
        lines += [f"These traits are never drawn: {names}.", ""]
    if rules.traits:
        lines += _table(("Trait", "Rule"), rules.traits.items())
    else:
        lines += ["No trait rules yet: they are taught (`contributing.md`).", ""]
    for variant in rules.variants:
        lines += [f"**{variant.when_trait}** varies: each NFT always gets the same one of", ""]
        lines += [*(f"- {option}" for option in variant.options), ""]
    return lines


def rules_markdown(character: Character) -> str:
    lines = [
        "# House-style rules",
        "",
        "Made from `character/` in the project. Change it there, not here.",
        "",
        "## Every SKIN",
        "",
        character.general,
        "",
        "## Redo reasons",
        "",
        "What ticking a reason on the review page adds to the next try.",
        "",
        *_table(
            ("Reason", "Fix"),
            ((key, r.fix or "(the note you type)") for key, r in character.reasons.items()),
        ),
    ]
    for slug, rules in character.collections.items():
        lines += _collection(slug, rules)
    count = len(character.references)
    pictures = ", ".join(f"`assets/{path.name}`" for path in character.references)
    lines += [
        "## The whole prompt",
        "",
        f"The first {'image is' if count == 1 else f'{count} images are'} {pictures}; the last is "
        "the NFT or picture.",
        "",
        "```text",
        build_mutation_prompt(
            character=character, note="", reference_count=count, traits=["<the figure's traits>"]
        ),
        "```",
        "",
    ]
    return "\n".join(lines)
