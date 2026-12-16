"""fraug's own chat skill, and that nothing of it reaches another character's."""

import re

import pytest
from test_skill import ROBOT, texts, unknown_names

from fraug.character import load_character, load_default
from fraug.skill import build


@pytest.fixture(scope="module")
def fraug():
    return texts(build(load_default()))


@pytest.fixture(scope="module")
def robot():
    return texts(build(load_character(ROBOT)))


def test_fraugs_rules_are_the_generators_own(fraug):
    character, rules = load_default(), fraug["references/rules.md"]
    assert character.general in rules
    assert all(r.fix in rules for r in character.reasons.values())
    for collection in character.collections.values():
        assert all(rule in rules for rule in collection.traits.values())
        assert all(o in rules for v in collection.variants for o in v.options)


def test_pictures_keep_their_names_and_bytes():
    character = load_default()
    files = build(character)
    assert files["assets/fraug-original.png"] == character.references[0].read_bytes()
    pairs = {name for name in files if name.startswith("assets/examples/")}
    assert len(pairs) == 8
    assert files["assets/examples/eyes-bad.webp"][:4] == b"RIFF"


def test_the_readme_says_where_it_works(fraug):
    text = " ".join(fraug["README.md"].split())
    assert "in a browser or on a phone can't make pictures" in text
    assert f"git clone {load_default().skill.home}.git ~/.claude/skills/fraug-skin" in text
    assert "What makes fraug different" in text


def test_nothing_of_fraug_is_in_the_robots_skill(robot):
    """ "fraug" may appear as the tool's name only: as a command, a path or "the fraug tool"."""
    fraug = load_default()
    foreign = [fraug.description, fraug.plain, fraug.home, fraug.skill.name, "sma11"]
    foreign += [slug for slug in fraug.collections]
    for name, text in robot.items():
        assert not re.search(r"frog|clay|\bgreen\b", text, re.I), name
        for words in foreign:
            assert words not in text, f"{name}: {words}"
        rest = re.sub(r"```.*?```|`[^`\n]+`", "", text, flags=re.S)  # commands and paths
        rest = re.sub(r"[Tt]he fraug (tool|chat tools|page)|\*\*fraug\*\*|[Ff]raugify", "", rest)
        assert "fraug" not in rest.lower(), name


def test_everything_fraugs_skill_names_exists(fraug):
    assert unknown_names(fraug, load_default()) == []
