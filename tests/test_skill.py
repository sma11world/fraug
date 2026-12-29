"""The chat skill, read as it's exported: for a character that's published and one that isn't."""

import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import MASCOT

from fraug.__main__ import COMMANDS
from fraug.character import Character, load_character, load_default, save_collection
from fraug.engine.config import own_references
from fraug.gallery import Gallery
from fraug.skill import build, fill
from fraug.skill.__main__ import main as command
from fraug.surfaces.mcp import tool_list

ROOT = Path(__file__).resolve().parents[1]
ROBOT = Path(__file__).parent / "fixtures" / "characters" / "robot"


def texts(files: dict[str, bytes]) -> dict[str, str]:
    return {name: data.decode() for name, data in files.items() if name.endswith(".md")}


@pytest.fixture(scope="module", params=[ROBOT, MASCOT], ids=["collection", "no collection"])
def shared(request, tmp_path_factory):
    """A published character: an engine repo, a skill repo and every word file."""
    root = tmp_path_factory.mktemp("shared") / "character"
    shutil.copytree(request.param, root)
    toml = (root / "character.toml").read_text()
    top, *tables = toml.partition("\n[[")
    (root / "character.toml").write_text(
        f'{top}\nhome = "https://github.com/example/it"\nnote_example = "shinier"\n'
        + "".join(tables)
        + '\n[skill]\nhome = "https://github.com/example/it-skin"\n'
    )
    (root / "skill" / "examples").mkdir(parents=True)
    for name in ("about", "reviewing", "history"):
        (root / "skill" / f"{name}.md").write_text(f"Words about robo's {name}.\n")
    for name in ("rust-bad", "rust-good"):
        (root / "skill" / "examples" / f"{name}.webp").write_bytes(b"x")
    return load_character(root)


@pytest.fixture(scope="module")
def published(shared):
    return texts(build(shared))


@pytest.fixture(scope="module")
def robot():
    return texts(build(load_character(ROBOT)))


# === building ===


def test_every_rule_of_every_collection_is_there_word_for_word(tmp_character):
    root, load = tmp_character
    second = replace(
        load(root).collection,
        slug="cdcdcdcd",
        policy="cd" * 28,
        traits={"Wheels": "Two wheels | never three."},
    )
    save_collection(root, second)
    rules = texts(build(load(root)))["references/rules.md"]
    assert "## Collection `abcdef01`" in rules and "## Collection `cdcdcdcd`" in rules
    assert "Two red lamps for eyes." in rules and "Two wheels \\| never three." in rules
    assert "- Two antennae." in rules


def test_building_twice_gives_the_same_bytes_and_writes_nothing(tmp_character):
    root, load = tmp_character
    before = {p: p.stat().st_mtime_ns for p in root.rglob("*")}
    assert build(load(root)) == build(load(root))
    assert {p: p.stat().st_mtime_ns for p in root.rglob("*")} == before


def test_an_unknown_placeholder_is_an_error():
    with pytest.raises(KeyError):
        fill("{nmae}", {"name": "robo"}, {})
    with pytest.raises(KeyError):
        fill("<!-- if hoem -->\nx\n<!-- end -->\n", {}, {"home": "x"})


def test_a_character_with_no_words_of_its_own_gets_no_empty_sections(robot):
    files = build(load_character(ROBOT))
    assert [name for name in files if name.startswith("assets/")] == ["assets/robot.png"]
    assert "references/history.md" not in files
    guide = robot["references/reviewing.md"]
    assert "a small tin wind-up robot" in guide and "`rust` (Rusty)" in guide
    assert "Example pairs" not in guide and "For robo" not in guide
    assert "**More tin**" in robot["references/lingo.md"]


def test_no_template_marks_are_left(published, robot):
    for files in (published, robot):
        for name, text in files.items():
            assert "<!-- " not in text and "{name" not in text, name
            assert "\n\n\n\n" not in text, name


# === everything the skill names exists ===

# On each person's computer only, so each must be ignored by git instead of existing here.
LOCAL = {".env", "data/", "library/", "collection/", "character/refs/mine/", "playbook/report.md"}
SUBCOMMANDS = {
    "prescreen": {"list", "record", "score"},
    "teach": {"list", "show", "propose"},
}


def code(text: str) -> list[str]:
    """Every command, path or name in code marks, in text or in a block."""
    blocks = re.findall(r"^ *```\w*\n(.*?)^ *```", text, re.M | re.S)
    inline = re.findall(r"`([^`\n]+)`", re.sub(r"^ *```.*?^ *```", "", text, flags=re.M | re.S))
    return [line.strip() for block in blocks for line in block.splitlines()] + inline


def unknown_calls(piece: str, character: Character) -> list[str]:
    """The fraug commands, make targets and chat tools in this piece of code that don't exist."""
    wrong = []
    for name, sub in re.findall(r"(?:bin/|^)fraug ([a-z][a-z-]*)(?: ([a-z]+))?", piece):
        if name not in COMMANDS or sub and sub not in SUBCOMMANDS.get(name, {sub}):
            wrong.append(f"fraug {name} {sub}")
    for names in re.findall(r"^make ([a-z-]+(?: [a-z-]+)*)", piece):
        for name in names.split():
            if f"\n{name}:" not in (ROOT / "Makefile").read_text():
                wrong.append(f"make {name}")
    if call := re.fullmatch(r"([a-z]+_?[a-z]+)\((.*)\)", piece):
        tools = {t["name"]: t["inputSchema"]["properties"] for t in tool_list(character)}
        arguments = set(re.findall(r"(\w+)=", call[2]))
        if call[1] not in tools or not arguments <= set(tools[call[1]]):
            wrong.append(piece)
    return wrong


def unknown_names(files: dict[str, str], character: Character) -> list[str]:
    """Everything named in the skill that doesn't exist, as 'file: name'."""
    package = set(build(character))
    wrong = []
    for file, text in files.items():
        if file in ("references/history.md", "references/rules.md"):
            continue  # the character's own words; the rules are checked against character/ above
        for piece in code(text):
            wrong += [f"{file}: {what}" for what in unknown_calls(piece, character)]
            if re.fullmatch(r"(\.\./)?(references|assets)/[\w./-]+", piece):
                if not any(n.startswith(piece.removeprefix("../")) for n in package):
                    wrong.append(f"{file}: {piece}")
            elif re.fullmatch(r"[a-z-]+\.md", piece):
                if f"references/{piece}" not in package:
                    wrong.append(f"{file}: {piece}")
            elif re.fullmatch(r"(src|character|data|library|playbook|collection)/\S*|\.env", piece):
                if any(piece == p or p[-1] == "/" and piece.startswith(p) for p in LOCAL):
                    continue
                if piece.startswith("character/collections/<slug>/"):  # made when first used
                    of = Gallery.at("<slug>", Path())
                    folders = (of.folder, of.pictures, of.picks_file.parent)
                    there = piece.rstrip("/") in map(str, folders)
                else:
                    there = (ROOT / piece.split("<")[0].rstrip("/")).exists()
                if not there:
                    wrong.append(f"{file}: {piece}")
        for link in re.findall(r"\]\((?!https?:)([^)]+)\)", text):
            if link not in package:
                wrong.append(f"{file}: link to {link}")
    return wrong


def test_the_local_paths_are_ignored_by_git():
    assert set((ROOT / ".gitignore").read_text().splitlines()) >= LOCAL


def test_everything_the_skill_names_exists(published, shared):
    assert unknown_names(published, shared) == []


@pytest.mark.parametrize(
    "made_up",
    [
        "`.venv/bin/fraug fly`",
        "`.venv/bin/fraug teach save`",
        "```sh\nmake money\n```",
        '`make_skin(colour="red")`',
        "`draw_skin(asset=…)`",
        "`references/nope.md`",
        "`src/fraug/playbook.py`",
        "`nope.md`",
        "[guide](references/nope.md)",
    ],
)
def test_the_check_catches_made_up_names(shared, made_up):
    assert len(unknown_names({"SKILL.md": f"Use\n{made_up}\n"}, shared)) == 1


def test_every_chat_tool_is_explained(published):
    for tool in tool_list(load_default()):
        assert tool["name"] in published["SKILL.md"], tool["name"]


def test_your_own_pictures_go_where_the_tool_looks(published, tmp_path):
    (tmp_path / "refs" / "mine").mkdir(parents=True)
    (tmp_path / "refs" / "mine" / "a.png").write_bytes(b"x")
    assert own_references(tmp_path)  # tmp_path is a character/ folder
    for text in published.values():
        assert "refs/mine" not in text.replace("character/refs/mine/", "")


def test_the_messages_setup_explains_are_ones_the_tool_says(published):
    said = " ".join(p.read_text() for p in (ROOT / "src" / "fraug").rglob("*.py"))
    said = re.sub(r'"\s*\n?\s*f?"', "", said)
    table = published["references/setup.md"].split("## Problems")[1]
    quoted = re.findall(r'^\| "([^"]+)"', table, re.M)
    assert len(quoted) >= 6
    assert [q for q in quoted if q.removesuffix(" …") not in said] == []


# === SKILL.md itself ===


def test_the_skill_file_is_short_and_valid(published, shared, robot):
    for files, name in ((published, shared.skill.name), (robot, "robo-skin")):
        text = files["SKILL.md"]
        _, head, body = text.split("---\n", 2)
        lines = dict(line.split(": ", 1) for line in head.splitlines())
        assert list(lines) == ["name", "description"] and lines["name"] == name
        description = json.loads(lines["description"])
        assert len(description) <= 1024
        for word in ("profile picture", "meme", "NFT", "uploads a picture"):
            assert word in description, word
        assert len(text.splitlines()) <= 120
        assert body.index("## 2. Make it") < body.index("references/reviewing.md")


def test_the_rules_that_always_hold_are_in_the_skill_file(published):
    always = " ".join(published["SKILL.md"].split("## Always")[1].split("## 1.")[0].split())
    for rule in (
        "Ask before every paid call",
        "wait for a yes",
        "Never approve, save a rule or spend on your own",
        "don't read or print `.env`",
        "only by fingerprint",
    ):
        assert rule in always, rule
    for name, text in published.items():
        assert "$0.0" not in text, f"{name} names a price; init says it"


def test_any_description_makes_a_valid_skill_file(robot):
    awkward = replace(load_character(ROBOT), description='a "tin": robot\nwith # bolts')
    head = build(awkward)["SKILL.md"].decode().split("---\n")[1]
    line = head.splitlines()[1]
    assert '(a "tin": robot with # bolts)' in json.loads(line.removeprefix("description: "))
    with pytest.raises(ValueError, match="Shorten description"):
        build(replace(load_character(ROBOT), description="tin " * 300))


# === a character that isn't published ===


def test_a_character_that_is_not_published_is_never_sent_to_a_repo(robot):
    everything = " ".join(robot.values())
    assert "git clone" not in everything and "pull request. Say" not in everything
    assert "Copy this folder" in robot["README.md"]


def test_without_a_collection_nothing_is_shared_or_taught(mascot):
    files = texts(build(mascot))
    everything = " ".join(files.values())
    for words in ("shared gallery.", "/teach", "fraug teach", "fraug batch", "trait rule"):
        assert words not in everything.replace("no shared gallery.", ""), words
    assert "full unit hex" in files["SKILL.md"] and "asset1 fingerprint" not in files["SKILL.md"]
    assert "fraug add-collection" in files["references/contributing.md"]


def test_one_part_can_hold_another():
    text = "<!-- if a -->\n1\n<!-- if b -->\n2\n<!-- end -->\n3\n<!-- end -->\n4\n"
    assert fill(text, {}, {"a": True, "b": True}) == "1\n2\n3\n4\n"
    assert fill(text, {}, {"a": True, "b": False}) == "1\n3\n4\n"
    assert fill(text, {}, {"a": False, "b": True}) == "4\n"


# === exporting ===


def everything(folder: Path) -> dict[str, bytes]:
    return {
        p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()
    }


@pytest.fixture
def repo(tmp_path, tmp_character):
    """A throwaway project whose character is the robot; its skill goes next to it."""
    root, _ = tmp_character
    project = tmp_path / "code" / "robo"
    project.mkdir(parents=True)
    root.rename(project / "character")
    return project, project.parent / "robo-skin"


def test_export_then_check_then_a_rule_changes(repo, capsys):
    project, dest = repo
    assert command(["--check"], root=project) == 1 and not dest.exists()
    assert command([], root=project) == 0
    assert everything(dest) == build(load_character(project / "character"))
    assert command(["--check"], root=project) == 0
    rules = project / "character" / "rules.toml"
    rules.write_text(rules.read_text().replace("No rust anywhere.", "No rust at all."))
    before = everything(dest)
    capsys.readouterr()
    assert command(["--check"], root=project) == 1
    assert "references/rules.md: out of date" in capsys.readouterr().out
    assert everything(dest) == before
    assert command([], root=project) == 0 and command(["--check"], root=project) == 0


def test_files_the_skill_no_longer_has_go_and_the_rest_stays(repo):
    project, dest = repo
    keep = {".git/HEAD": b"ref", "LICENSE": b"MIT", "LICENSE-ART.md": b"CC", "README.md": b"old"}
    for name, data in keep.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_bytes(data)
    assert command([], root=project) == 0  # a new repo: only a README, a license and .git
    (dest / "references" / "playbook.md").write_text("gone in this version")
    (dest / "assets" / "examples").mkdir()
    (dest / "assets" / "examples" / "a-bad.webp").write_bytes(b"x")
    (dest / "notes.txt").write_text("mine")
    assert command([], root=project) == 0
    now = everything(dest)
    assert "references/playbook.md" not in now and "assets/examples/a-bad.webp" not in now
    assert now["notes.txt"] == b"mine" and now["README.md"] != b"old"
    assert all(now[name] == data for name, data in keep.items() if name != "README.md")


@pytest.mark.parametrize(
    ("there", "why"),
    [
        ({"README.md": "my project", "src/app.py": "x"}, "isn't a skill's folder: it has src"),
        ({"assets/logo.png": "x"}, "isn't a skill's folder: it has assets"),
        ({"SKILL.md": "---\nname: pdf-tools\n---\n"}, "another skill, pdf-tools, not robo-skin"),
        ({"SKILL.md": "just notes"}, "another skill, with no name"),
    ],
)
def test_a_folder_that_holds_something_else_is_left_alone(repo, capsys, there, why):
    project, dest = repo
    for name, text in there.items():
        (dest / name).parent.mkdir(parents=True, exist_ok=True)
        (dest / name).write_text(text)
    before = everything(dest)
    assert command([str(dest)], root=project) == 1
    assert why in capsys.readouterr().err and everything(dest) == before


def test_the_project_itself_and_links_out_of_the_folder_are_refused(repo, tmp_path):
    project, dest = repo
    before = everything(project)
    assert command([str(project)], root=project) == 1 and everything(project) == before
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "mine.md").write_text("mine")
    command([], root=project)
    shutil.rmtree(dest / "references")
    (dest / "references").symlink_to(elsewhere)
    assert command([], root=project) == 1
    assert everything(elsewhere) == {"mine.md": b"mine"}


def test_a_broken_character_leaves_the_old_skill(repo):
    project, dest = repo
    command([], root=project)
    before = everything(dest)
    (project / "character" / "rules.toml").write_text("general = 3")
    assert command([], root=project) == 1 and everything(dest) == before
