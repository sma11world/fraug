import tomllib
from pathlib import Path
from types import MappingProxyType

import pytest

from fraug.character import (
    DEFAULT_MEME,
    DEFAULT_MEME_CHOSEN,
    DEFAULT_REFINE,
    check_character,
    load_character,
    skill_name,
)

FIXTURES = Path(__file__).parent / "fixtures" / "characters"
ROBOT = FIXTURES / "robot"


@pytest.fixture
def robot():
    return load_character(ROBOT)


def test_the_robot_loads_with_its_own_identity(robot):
    assert robot.name == "robo"
    assert robot.description == "a small tin wind-up robot"
    assert robot.references == (ROBOT / "refs" / "robot.png",)
    assert robot.default_collection == "abcdef01"
    assert robot.collection.policy.startswith("abcdef01")
    assert robot.general.startswith("Robot first")
    assert list(robot.reasons) == ["rust", "other"]


def test_missing_optional_templates_fall_back_to_the_neutral_defaults(robot):
    assert robot.templates.pfp.startswith("{base} robo")
    assert robot.templates.meme == DEFAULT_MEME
    assert robot.templates.meme_chosen == DEFAULT_MEME_CHOSEN
    assert robot.templates.refine == DEFAULT_REFINE


def test_the_default_templates_carry_no_character():
    for template in (DEFAULT_MEME, DEFAULT_MEME_CHOSEN, DEFAULT_REFINE):
        assert "fraug" not in template.lower()


def test_mappings_are_read_only(robot):
    assert isinstance(robot.reasons, MappingProxyType)
    assert isinstance(robot.collections, MappingProxyType)
    assert isinstance(robot.collection.traits, MappingProxyType)
    with pytest.raises(TypeError):
        robot.collection.traits["Laser Eyes"] = "x"


def test_the_robot_collection_rules(robot):
    rules = robot.collection
    assert rules.kept_traits(["Ear Tag", "Earring", "Tears", "Laser Eyes"]) == [
        "Tears",
        "Laser Eyes",
    ]
    assert rules.trait_rules(["Laser Eyes", "Hat"]) == ["Two red lamps for eyes."]
    assert rules.variant_rules(["Hat"], "asset1x") == []
    assert rules.variant_rules(["Antenna"], "") == []
    picked = rules.variant_rules(["Antenna"], "asset1x")
    assert len(picked) == 1 and picked[0] in rules.variants[0].options
    assert rules.variant_rules(["Antenna"], "asset1x") == picked


# Validation: each case copies the robot, breaks one thing, and names the message it expects.


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, f"{old!r} not in {path}"
    path.write_text(text.replace(old, new))


def _append(path: Path, text: str) -> None:
    path.write_text(path.read_text() + text)


COLLECTION = "collections/abcdef01/collection.toml"
POLICY = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef01"

BREAKS = {
    "reason without fix": (
        lambda r: _edit(r / "rules.toml", 'fix = "No rust anywhere."\n', ""),
        "rules.toml: reasons.rust.fix: missing",
    ),
    "reason as a plain string": (
        lambda r: _append(r / "rules.toml", "\n[reasons2]\n"),
        "rules.toml: reasons2: unknown key",
    ),
    "unknown key in a reason": (
        lambda r: _edit(r / "rules.toml", 'label = "Rusty"', 'label = "Rusty"\ncolour = "red"'),
        "rules.toml: reasons.rust.colour: unknown key",
    ),
    "unknown key in a quick note": (
        lambda r: _edit(
            r / "character.toml", 'label = "More tin"', 'label = "More tin"\nicon = "x"'
        ),
        "character.toml: quick_notes[0].icon: unknown key",
    ),
    "accent not a colour": (
        lambda r: _edit(r / "character.toml", '"#4a6fa5"', '"blue"'),
        "character.toml: accent: must be a colour",
    ),
    "home not a link": (
        lambda r: _edit(
            r / "character.toml", 'accent = "#4a6fa5"', 'accent = "#4a6fa5"\nhome = "my site"'
        ),
        "character.toml: home: must be an http(s) link",
    ),
    "schema missing": (
        lambda r: _edit(r / "character.toml", "schema = 1\n", ""),
        "character.toml: schema: missing",
    ),
    "schema unknown": (
        lambda r: _edit(r / "character.toml", "schema = 1", "schema = 2"),
        "character.toml: schema: unknown version 2",
    ),
    "reference missing": (
        lambda r: (r / "refs" / "robot.png").unlink(),
        "character.toml: references: refs/robot.png does not exist",
    ),
    "reference outside": (
        lambda r: _edit(r / "character.toml", '"refs/robot.png"', '"../robot.png"'),
        "character.toml: references: ../robot.png is outside the character folder",
    ),
    "reference not an image": (
        lambda r: _edit(r / "character.toml", '"refs/robot.png"', '"rules.toml"'),
        "character.toml: references: rules.toml is not a PNG, JPEG or WebP",
    ),
    "no references": (
        lambda r: _edit(r / "character.toml", '["refs/robot.png"]', "[]"),
        "character.toml: references: needs at least one image",
    ),
    "pfp missing": (
        lambda r: (r / "prompts.toml").write_text('meme = "{refs} {name}"\n'),
        "prompts.toml: pfp: missing",
    ),
    "unknown placeholder": (
        lambda r: _append(r / "prompts.toml", 'refine = "{note} {figure}"\n'),
        "prompts.toml: refine: unknown placeholder {figure}",
    ),
    "broken placeholder": (
        lambda r: _append(r / "prompts.toml", 'meme = "{refs"\n'),
        "prompts.toml: meme: broken placeholder",
    ),
    "naming": (
        lambda r: _edit(r / "character.toml", '"fingerprint-only"', '"readable"'),
        "character.toml: naming: must be one of: fingerprint-only",
    ),
    "policy not hex": (
        lambda r: _edit(r / COLLECTION, POLICY, "abcdef01xyz"),
        f"{COLLECTION}: policy: must be 56 lowercase hex characters",
    ),
    "folder not the policy": (
        lambda r: _edit(r / COLLECTION, POLICY, "1" * 56),
        f"{COLLECTION}: policy: folder must be named 11111111",
    ),
    "policy twice": (
        lambda r: (
            (r / "collections" / "abcdef01x").mkdir(),
            (r / "collections" / "abcdef01x" / "collection.toml").write_text(
                (r / COLLECTION).read_text()
            ),
        ),
        "collections/abcdef01x/collection.toml: policy: also used by collections/abcdef01",
    ),
    "default collection unknown": (
        lambda r: _edit(r / "character.toml", '= "abcdef01"', '= "00000000"'),
        "character.toml: default_collection: no collection folder collections/00000000",
    ),
    "rule for a dropped trait": (
        lambda r: _edit(r / COLLECTION, "[traits]\n", '[traits]\n"Ear Tag" = "never sent"\n'),
        f"{COLLECTION}: traits.Ear Tag: this trait is dropped",
    ),
    "one variant option": (
        lambda r: _edit(r / COLLECTION, '"One antenna.", "Two antennae.", "No antenna."', '"x"'),
        f"{COLLECTION}: variants[0].options: needs at least two options",
    ),
    "unknown key": (
        lambda r: _edit(r / "character.toml", "name =", "nmae ="),
        "character.toml: nmae: unknown key",
    ),
    "wrong type": (
        lambda r: _edit(r / "rules.toml", "general = ", "general = 42 #"),
        "rules.toml: general: must be a string",
    ),
    "source missing": (
        lambda r: _edit(r / COLLECTION, "[source]", "[elsewhere]"),
        f"{COLLECTION}: source: missing",
    ),
    "source chain unknown": (
        lambda r: _edit(r / COLLECTION, 'chain = "cardano"', 'chain = "ethereum"'),
        f"{COLLECTION}: source.chain: must be one of: cardano",
    ),
    "source assets zero": (
        lambda r: _edit(r / COLLECTION, "assets = 42", "assets = 0"),
        f"{COLLECTION}: source.assets: must be at least 1",
    ),
    "source added not a date": (
        lambda r: _edit(r / COLLECTION, 'added = "2026-12-14"', 'added = "last week"'),
        f"{COLLECTION}: source.added: must be a date, YYYY-MM-DD",
    ),
    "source unknown key": (
        lambda r: _edit(r / COLLECTION, "assets = 42", 'assets = 42\nname = "x"'),
        f"{COLLECTION}: source.name: unknown key",
    ),
    "not TOML": (
        lambda r: _append(r / "rules.toml", "this is = = not toml\n"),
        "rules.toml: not valid TOML",
    ),
}


@pytest.fixture
def broken(tmp_path):
    import shutil

    root = tmp_path / "robot"
    shutil.copytree(ROBOT, root)
    return root


@pytest.mark.parametrize("case", BREAKS, ids=list(BREAKS))
def test_each_problem_is_refused_and_named(broken, case):
    from fraug.character import CharacterError, check_character

    breaker, expected = BREAKS[case]
    breaker(broken)
    problems = check_character(broken)
    assert any(p.startswith(expected) for p in problems), problems
    with pytest.raises(CharacterError) as error:
        load_character(broken)
    assert error.value.problems == problems


def test_every_problem_is_reported_not_only_the_first(broken):
    from fraug.character import check_character

    for case in ("schema unknown", "naming", "one variant option", "unknown placeholder"):
        BREAKS[case][0](broken)
    assert len(check_character(broken)) == 4


# Saving a collection (the review tools write rules with this).


def test_a_saved_collection_loads_back_equal(broken):
    from dataclasses import replace

    from fraug.character import Source, save_collection

    rules = load_character(broken).collection
    assert rules.source == Source(chain="cardano", assets=42, added="2026-12-14")
    changed = replace(
        rules,
        source=Source(chain="cardano", assets=43, added="2026-12-15"),
        traits=MappingProxyType({**rules.traits, "Top Hat": 'A tall "black" hat.\nOn top.'}),
    )
    save_collection(broken, changed)
    assert load_character(broken).collection == changed


def test_an_invalid_collection_is_never_written(broken):
    from dataclasses import replace

    from fraug.character import CharacterError, save_collection

    path = broken / COLLECTION
    before = path.read_bytes()
    rules = load_character(broken).collection
    bad = replace(rules, traits=MappingProxyType({"Ear Tag": "never sent"}))
    with pytest.raises(CharacterError, match="traits.Ear Tag"):
        save_collection(broken, bad)
    assert path.read_bytes() == before
    assert not list(path.parent.glob("*.tmp"))


def test_a_new_collection_cannot_reuse_a_policy(broken):
    from dataclasses import replace

    from fraug.character import CharacterError, save_collection

    rules = load_character(broken).collection
    with pytest.raises(CharacterError, match="also used by collections/abcdef01"):
        save_collection(broken, replace(rules, slug="abcdef01x"))
    assert not (broken / "collections" / "abcdef01x").exists()


def test_the_robot_has_its_own_chips_quick_notes_and_words(robot):
    from fraug.character import QuickNote, Reason

    assert dict(robot.reasons) == {
        "rust": Reason("Rusty", "No rust anywhere."),
        "other": Reason("Other", ""),
    }
    assert robot.quick_notes == (QuickNote("More tin", "Shinier tin, more rivets."),)
    assert (robot.plain, robot.accent, robot.home) == ("original tin robo", "#4a6fa5", "")


def test_plain_defaults_to_the_original_character(broken):
    _edit(broken / "character.toml", 'plain = "original tin robo"\n', "")
    assert load_character(broken).plain == "original robo"


# === the chat skill's own words ===


def test_a_character_with_no_skill_folder_gets_a_name_and_nothing_else(robot):
    assert (robot.skill.name, robot.skill.home, robot.skill.examples) == ("robo-skin", "", ())
    assert robot.skill.about is robot.skill.reviewing is robot.skill.history is None


def test_the_default_skill_name_is_a_valid_one():
    assert skill_name("Robo Cat!") == "robo-cat-skin"
    assert skill_name("Zoé Ünit") == "zoe-unit-skin" and skill_name("ロボ") == "skin"


@pytest.mark.parametrize("name", ["Robo", "-robo", "robo--skin", "robo_skin", "r" * 65, ""])
def test_a_skill_name_outside_the_limits_is_refused(broken, name):
    with (broken / "character.toml").open("a") as file:
        file.write(f'\n[skill]\nname = "{name}"\n')
    assert any("character.toml: skill.name" in p for p in check_character(broken))


def test_unknown_skill_files_and_lonely_examples_are_named(broken):
    examples = broken / "skill" / "examples"
    examples.mkdir(parents=True)
    (broken / "skill" / "abuot.md").write_text("x")
    (examples / "eyes-bad.webp").write_bytes(b"x")
    (examples / "eyes.webp").write_bytes(b"x")
    problems = check_character(broken)
    assert len(problems) == 3, problems
    assert any("skill/abuot.md" in p for p in problems)
    assert any("eyes-good.webp is missing" in p for p in problems)
    (broken / "skill" / "abuot.md").unlink()
    (examples / "eyes.webp").unlink()
    (examples / "eyes-good.webp").write_bytes(b"x")
    assert check_character(broken) == []


# === no collection ===


def test_a_character_needs_no_collection(mascot):
    assert check_character(mascot.root) == []
    assert mascot.default_collection == "" and not mascot.collections
    rules = mascot.collection
    assert rules.kept_traits(["Hat", "Earring"]) == ["Hat", "Earring"]
    assert rules.trait_rules(["Hat"]) == rules.variant_rules(["Hat"], "seed") == []


def test_the_default_collection_is_needed_once_there_are_collections(broken):
    _edit(broken / "character.toml", 'default_collection = "abcdef01"\n', "")
    [problem] = check_character(broken)
    assert problem == "character.toml: default_collection: missing: say which one it is: abcdef01"


@pytest.mark.parametrize(
    "end", ["", "\n", "\n\n# its skill\n[skill]\nname = 'ollie-skin'\n", "\n\n\n"]
)
def test_setting_the_default_adds_one_line_and_keeps_the_rest(tmp_path, end):
    from fraug.character import set_default_collection

    path = tmp_path / "character.toml"
    before = "# mine\nschema = 1  # keep\nname = 'ollie'" + end
    path.write_text(before)
    set_default_collection(tmp_path, "cdcdcdcd")
    after = path.read_text()
    assert tomllib.loads(after) == {**tomllib.loads(before), "default_collection": "cdcdcdcd"}
    assert after.replace('default_collection = "cdcdcdcd"\n', "").strip() == before.strip()


# === one and many ===


@pytest.mark.parametrize(
    ("name", "one", "many"),
    [
        ("robo", "a robo", "robos"),
        ("Owl", "an Owl", "Owls"),
        ("fox", "a fox", "foxes"),
        ("Finch", "a Finch", "Finches"),
        ("pony", "a pony", "ponies"),
        ("monkey", "a monkey", "monkeys"),
    ],
)
def test_a_name_gets_its_article_and_plural(broken, name, one, many):
    _edit(broken / "character.toml", 'name = "robo"', f'name = "{name}"')
    character = load_character(broken)
    assert (character.one, character.plural) == (one, many)


def test_a_character_can_say_its_own_article_and_plural(broken):
    words = 'name = "unicorn wolf"\narticle = "a"\nplural = "unicorn wolves"'
    _edit(broken / "character.toml", 'name = "robo"', words)
    character = load_character(broken)
    assert (character.one, character.plural) == ("a unicorn wolf", "unicorn wolves")
    _edit(broken / "character.toml", 'article = "a"', 'article = "the"')
    assert check_character(broken) == ['character.toml: article: must be "a" or "an"']
