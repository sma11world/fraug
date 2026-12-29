"""This character's own tests. Add one for what must never change."""

from fraug.character import check_character, load_default
from fraug.skill import build


def test_its_files_are_valid_and_its_skill_builds():
    character = load_default()
    assert check_character(character.root) == []
    assert "SKILL.md" in build(character)
