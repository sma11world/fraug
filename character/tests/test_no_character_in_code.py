"""The character lives in character/, never in the engine (spec/SPEC-pack-format.md).

"fraug" is the harness's own name, so it's allowed; words that describe the character are not.
"""

import json
import re
from pathlib import Path

from fraug.character import load_character, load_default

REPO = Path(__file__).resolve().parents[2]
SRC, TESTS = REPO / "src" / "fraug", REPO / "tests"
CHARACTER_WORDS = re.compile(r"frog|clay", re.IGNORECASE)


def test_no_character_words_in_the_engine():
    found = [
        f"{path.relative_to(SRC.parent)}:{number}: {line.strip()}"
        for path in sorted(SRC.rglob("*.py"))
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if CHARACTER_WORDS.search(line)
    ]
    assert not found, "character wording belongs in character/:\n" + "\n".join(found)


def test_no_character_words_or_colour_in_the_page():
    """The page takes its words and colour from /api/state (spec/SPEC-surfaces.md)."""
    found = [
        f"{path.name}:{number}: {line.strip()}"
        for path in sorted((SRC / "surfaces" / "static").glob("*.html"))
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if CHARACTER_WORDS.search(line) or re.search(r"3f8f3a|2c6b28|\bgreen\b", line, re.I)
    ]
    assert not found, "character wording belongs in character/:\n" + "\n".join(found)


def test_no_character_words_in_the_skill_templates():
    found = [
        f"{path.name}:{number}: {line.strip()}"
        for path in sorted((SRC / "skill" / "templates").glob("*.md"))
        for number, line in enumerate(path.read_text().splitlines(), start=1)
        if CHARACTER_WORDS.search(line) or re.search(r"e97a1f|sma11|\bgreen\b", line, re.I)
    ]
    assert not found, "character wording belongs in character/:\n" + "\n".join(found)


def test_the_engines_tests_are_about_made_up_characters():
    """They pass whoever lives in character/: fraug's policy, words and rules are tested here."""
    fraug = load_default()
    own = [fraug.description, fraug.plain, fraug.general]
    for rules in fraug.collections.values():
        own += [rules.slug, rules.policy, *rules.traits.values()]
    for path in sorted(TESTS.rglob("*.py")):
        text = path.read_text()
        assert not CHARACTER_WORDS.search(text), path.name
        assert not [words for words in own if words in text], path.name


def test_another_character_says_nothing_of_this_one(tmp_path):
    from conftest import png_bytes
    from test_skill import ROBOT

    from fraug.engine import Config, Engine, Job, Library
    from fraug.surfaces import mcp
    from fraug.surfaces.studio import Studio

    robot = load_character(ROBOT)
    engine = Engine(
        character=robot,
        config=Config("fake/model", 0.04, 3, 10.0, list(robot.references)),
        library=Library(tmp_path / "library"),
        ledger=tmp_path / "data" / "ledger.jsonl",
        model=lambda *a, **k: None,
    )
    studio = Studio(engine, collection=None, data_dir=tmp_path / "data")
    items = [studio.add_meme(png_bytes(), "a.png"), studio.add_upload(png_bytes(), "b.png")]
    said = [engine.preview(Job(item)).prompt for item in items]
    said += [json.dumps(studio.words()), mcp.instructions(robot), json.dumps(mcp.tool_list(robot))]
    for text in said:
        assert not re.search(r"frog|clay|\bgreen\b|sma11|e97a1f", text, re.I), text


def test_a_new_character_gets_nothing_of_this_one(tmp_path):
    """Made from the real engine: small, and only the engine's own files may say fraug."""
    from conftest import png_bytes

    from fraug.kit import ENGINE_PATHS, OWN_PATHS
    from fraug.kit.new import Answers, make_project

    (tmp_path / "toy.png").write_bytes(png_bytes())
    project = tmp_path / "ollie"
    make_project(project, Answers("ollie", "a round blue owl", (tmp_path / "toy.png",)))
    files = [p for p in project.rglob("*") if p.is_file() and ".git" not in p.parts]
    assert sum(p.stat().st_size for p in files) < 5_000_000
    fraug = load_default()
    own = [fraug.description, fraug.plain, fraug.home, fraug.skill.home, "sma11", "clay", "frog"]
    own += list(fraug.collections)
    for path in files:
        rel = path.relative_to(project)
        assert rel.parts[0] not in OWN_PATHS or rel.parts[0] in ("character", "README.md"), rel
        if rel.parts[0] not in ENGINE_PATHS and path.suffix != ".png":
            text = path.read_text()
            assert not [word for word in own if word in text], rel


def test_the_guides_hold_for_every_character():
    fraug = load_default()
    own = [fraug.description, fraug.plain, fraug.skill.home, *fraug.collections]
    for path in sorted((REPO / "docs").glob("*.md")):
        text = path.read_text()
        assert not CHARACTER_WORDS.search(text), path.name
        assert not [words for words in own if words in text], path.name
