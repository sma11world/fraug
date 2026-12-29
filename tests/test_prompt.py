"""The prompts the engine builds, for the made-up characters."""

import pytest

import fraug.engine.prompts as _prompt


def test_another_character_needs_no_code():
    from pathlib import Path

    from fraug.character import load_character

    robot = load_character(Path(__file__).parent / "fixtures" / "characters" / "robot")
    prompts = [
        _prompt.build_mutation_prompt(
            character=robot, note="", reference_count=1, traits=["Antenna", "Laser Eyes"], seed="a"
        ),
        _prompt.build_prompt(character=robot, note="", reference_count=1),
        _prompt.build_prompt(character=robot, note="", reference_count=1, chosen=True),
        _prompt.build_refine_prompt(character=robot, note="add a bow tie"),
    ]
    assert "Two red lamps for eyes." in prompts[0] and "Robot first" in prompts[0]
    for prompt in prompts:
        assert "robo" in prompt
        assert "fraug" not in prompt.lower()


def test_a_note_goes_last_word_for_word(robot):
    for build, more in (
        (_prompt.build_prompt, {}),
        (_prompt.build_mutation_prompt, {"traits": []}),
    ):
        plain = build(character=robot, note="   ", reference_count=1, **more)
        noted = build(character=robot, note="  one lamp off ", reference_count=1, **more)
        assert noted.startswith(plain.rstrip()) and noted.endswith("one lamp off")


def test_the_figure_comes_after_every_reference(robot):
    two = _prompt.build_mutation_prompt(character=robot, note="", reference_count=2, traits=[])
    assert two.startswith("Images 1 to 2 show robo") and "Image 3 is a toy figure" in two


@pytest.mark.parametrize("source", ["upload", "nft", "collection"])
def test_a_character_without_a_collection_gets_every_prompt(mascot, source):
    prompt = _prompt.build_mutation_prompt(
        character=mascot,
        note="",
        reference_count=1,
        traits=["Hat: Beanie"],
        source=source,
        seed="a",
    )
    assert "Owl first" in prompt and "Hat: Beanie" in prompt and "ollie" in prompt
    assert "a round blue owl" in _prompt.build_prompt(character=mascot, note="", reference_count=1)
