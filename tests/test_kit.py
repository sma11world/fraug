"""A project for another character (spec/SPEC-fork-kit.md). Projects are made in temporary folders
only. `make test-kit` runs a new project's own tests; here its files are checked."""

import json
import re
import subprocess
import tomllib
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from conftest import ROBOT, copy_character, png_bytes
from PIL import Image
from test_sources import NAMES, NEW, FakeKoios

from fraug.character import check_character, load_character
from fraug.engine.prompts import build_mutation_prompt, build_prompt
from fraug.kit import COPIED_ONCE, ENGINE_HOME, ENGINE_PATHS, OWN_PATHS, ROOT, KitError, new, ready
from fraug.kit import __main__ as kit
from fraug.kit import update as updating
from fraug.kit.new import Answers, make_project
from fraug.skill import build
from fraug.sources.cardano import fingerprint
from fraug.sources.registry import Entry


def sh(folder, *args):
    return subprocess.run(args, cwd=folder, capture_output=True, text=True, check=True).stdout


def listed(folder):
    return {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}


@pytest.fixture(autouse=True)
def somebody(monkeypatch, tmp_path_factory):
    """A git identity for these tests only, and none of this machine's git settings."""
    nowhere = tmp_path_factory.mktemp("home")
    monkeypatch.setenv("HOME", str(nowhere))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(nowhere / "none"))
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "Test")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "test@example.invalid")


@pytest.fixture
def engine(tmp_path):
    """A small stand-in for this repo: a few engine files, its own character and private files."""
    root = tmp_path / "engine"
    files = {
        "src/fraug/a.py": "1",
        "tests/test_a.py": "1",
        "Makefile": "x",
        "pyproject.toml": "x",
        "config.json": "{}",
        ".gitignore": ".env\ndata/\nlibrary/\n",
        ".env.example": "x",
        "LICENSE": "MIT",
        "LICENSE-ART.md": "art",
        "README.md": "theirs",
        "character/character.toml": "theirs",
        "spec/SPEC.md": "x",
        ".env": "FAL_KEY=secret",
        "data/settings.json": "{}",
        "library/x/input.png": "x",
        "src/fraug/local-notes.txt": "not in git",
    }
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    sh(root, "git", "init", "-q")
    sh(root, "git", "add", "-A")
    sh(root, "git", "rm", "-q", "--cached", "src/fraug/local-notes.txt")
    sh(root, "git", "commit", "-q", "-m", "v1")
    return root


@pytest.fixture
def picture(tmp_path):
    path = tmp_path / "mine.png"
    path.write_bytes(png_bytes(size=(600, 600)))
    return path


def told(picture, name="ollie", description="a round blue owl", **more):
    return Answers(new.check_name(name), new.check_description(description), (picture,) * 2, **more)


# === make_project ===


def test_a_project_holds_the_engine_and_the_starter_and_nothing_private(engine, picture, tmp_path):
    dest = tmp_path / "ollie"
    assert make_project(dest, told(picture), source=engine) == ""
    assert {f for f in listed(dest) if not f.startswith(".git/")} == {
        *("src/fraug/a.py", "tests/test_a.py", "Makefile", "pyproject.toml"),
        *("config.json", ".gitignore", ".env.example", "LICENSE", "README.md"),
        *("character/character.toml", "character/prompts.toml", "character/rules.toml"),
        *("character/refs/ollie-1.png", "character/refs/ollie-2.png"),
        "character/tests/test_this_character.py",
    }
    assert "theirs" not in (dest / "README.md").read_text()
    assert sh(dest, "git", "status", "--porcelain") == ""
    assert sh(dest, "git", "log", "--format=%s").splitlines() == ["ollie: a new character"]
    assert sh(dest, "git", "remote", "get-url", "fraug").strip() == ENGINE_HOME
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


def test_the_starter_makes_a_whole_character(engine, picture, tmp_path):
    make_project(tmp_path / "ollie", told(picture), source=engine)
    character = load_character(tmp_path / "ollie" / "character")
    assert character.one == "an ollie" and not character.collections and not character.home
    assert list(character.reasons) == ["likeness", "background", "invented", "other"]
    pfp = build_mutation_prompt(character=character, note="", reference_count=2, traits=[])
    assert pfp.startswith("Images 1 to 2 show ollie: a round blue owl. Image 3 is")
    assert "One character only: ollie, once" in pfp and "  " not in pfp and "<<" not in pfp
    assert "a round blue owl" in build_prompt(character=character, note="", reference_count=2)
    assert "# ollie-skin" in build(character)["README.md"].decode()


@pytest.mark.parametrize(
    ("name", "description"),
    [
        ('Ro"bo', 'a "tin" robot'),
        ("Zoé", "un hibou\nbleu, très rond."),
        ("back\\slash", "ends in a \\"),
        ("{base}", "a {weird} one with {{ and }"),
        ("ロボ", "小さなロボット"),
        ('"""x', "'''\t#\x00[x]"),
    ],
)
def test_awkward_answers_still_make_a_valid_character(engine, picture, tmp_path, name, description):
    dest = tmp_path / "it"
    make_project(dest, told(picture, name, description, home="https://x.y/z"), source=engine)
    assert check_character(dest / "character") == []
    character = load_character(dest / "character")
    assert character.name == new.check_name(name) and character.home == "https://x.y/z"
    assert character.description == new.check_description(description)
    prompt = build_mutation_prompt(character=character, note="", reference_count=1, traits=[])
    assert f"shows {character.name}: {character.description}." in prompt
    build(character)


def test_pictures_are_upright_pngs_without_what_a_phone_adds(engine, tmp_path):
    photo = tmp_path / "IMG 1.jpeg"
    exif = Image.Exif()
    exif[0x0112] = 6  # held sideways
    exif[0x010F] = "PhoneMaker"
    Image.new("RGB", (3000, 1000), "blue").save(photo, exif=exif)
    answers = Answers("ollie", "an owl", new.check_pictures([photo]))
    make_project(tmp_path / "ollie", answers, source=engine)
    saved = tmp_path / "ollie" / "character" / "refs" / "ollie-1.png"
    with Image.open(saved) as image:
        assert image.format == "PNG" and image.size == (683, 2048)
        assert not image.getexif()
    assert b"PhoneMaker" not in saved.read_bytes()


def test_a_policy_gives_the_project_its_first_collection(engine, picture, tmp_path):
    policy, names = "cd" * 28, ["4669673031", "4669673032"]
    rows = [{"fingerprint": fingerprint(policy, n), "name_hex": n} for n in names]
    entry = Entry(policy, policy[:8], 2, date(2026, 12, 15).isoformat())
    make_project(tmp_path / "o", told(picture, collection=(entry, rows)), source=engine)
    character = load_character(tmp_path / "o" / "character")
    assert character.default_collection == "cdcdcdcd" and character.collection.policy == policy
    toml = (tmp_path / "o" / "character" / "character.toml").read_text()
    assert 'default_collection = "cdcdcdcd"\n\n# One-click' in toml
    tracked = sh(tmp_path / "o", "git", "ls-files").split()
    assert "character/collections/cdcdcdcd/picks/fingerprints.txt" in tracked
    assert not [f for f in tracked if f.startswith("data/")]
    index = tmp_path / "o" / "data" / "sources" / "cdcdcdcd" / "index.json"
    assert json.loads(index.read_text()) == rows


def test_a_folder_in_use_is_refused(engine, picture, tmp_path):
    used = tmp_path / "used"
    used.mkdir()
    (used / "a.txt").write_text("mine")
    for dest, why in (
        (used, "already has something in it"),
        (used / "a.txt", "already has something in it"),
        (engine / "new", "inside this project"),
        (engine, "inside this project"),
        (tmp_path / "no" / "where", "doesn't exist"),
    ):
        with pytest.raises(KitError, match=why):
            make_project(dest, told(picture), source=engine)
    assert listed(used) == {"a.txt"}
    (tmp_path / "empty").mkdir()
    make_project(tmp_path / "empty", told(picture), source=engine)
    assert (tmp_path / "empty" / "Makefile").exists()


def test_a_failure_halfway_leaves_nothing(engine, picture, tmp_path, monkeypatch):
    def fail(project, name):
        assert (project / "character" / "character.toml").exists()
        raise RuntimeError("stop")

    monkeypatch.setattr(new, "_first_commit", fail)
    before = sorted(p.name for p in tmp_path.iterdir())
    with pytest.raises(RuntimeError, match="stop"):
        make_project(tmp_path / "ollie", told(picture), source=engine)
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_without_a_git_identity_the_files_are_staged(engine, picture, tmp_path, monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "")
    note = make_project(tmp_path / "ollie", told(picture), source=engine)
    assert "staged but not committed" in note
    assert "A  Makefile" in sh(tmp_path / "ollie", "git", "status", "--porcelain")


@pytest.mark.parametrize(
    ("check", "bad", "why"),
    [
        (new.check_name, " \n", "Give it a name"),
        (new.check_name, "!!", "Give it a name"),
        (new.check_name, "x" * 41, "41 characters"),
        (new.check_description, " . ", "in one line"),
        (new.check_description, "x" * 201, "201 characters"),
        (new.check_home, "github.com/me", "web address"),
        (new.check_pictures, [], "1 to 4"),
        (new.check_pictures, ["a"] * 5, "1 to 4"),
        (new.check_pictures, ["/nowhere/a.png"], "no picture at"),
        (new.check_pictures, [__file__], "isn't a PNG"),
    ],
)
def test_each_wrong_answer_is_explained(check, bad, why):
    with pytest.raises(KitError, match=why):
        check(bad)


# === fraug new-character ===


def command(engine, *argv, answers=None, koios=None):
    """Run it. answers=None: no terminal. Returns (exit code, what it said, unused answers)."""
    said, left = [], list(answers or [])
    parsed = {}

    def capture(args, **_):
        parsed["args"] = args
        return 0

    real, kit.new_character = kit.new_character, capture
    try:
        kit.main(["new", *map(str, argv)])
    finally:
        kit.new_character = real
    code = kit.new_character(
        parsed["args"],
        ask=None if answers is None else lambda question: left.pop(0),
        say=said.append,
        get_json=(koios or FakeKoios()).get_json,
        source=engine,
        today=date(2026, 12, 15),
    )
    return code, "\n".join(said), left


def test_five_answers_and_a_yes_make_a_project(engine, picture, tmp_path):
    spaced = tmp_path / "my owl.png"
    spaced.write_bytes(picture.read_bytes())
    dragged = str(spaced).replace(" ", "\\ ") + f" '{picture}' "
    answers = ["ollie", "a round blue owl", dragged, NEW, "https://example.com/ollie", "y"]
    code, said, left = command(engine, tmp_path / "ollie", answers=answers)
    assert code == 0 and not left, said
    assert "ollie, a round blue owl" in said and "3 under policy cdcdcd…cdcd" in said
    character = load_character(tmp_path / "ollie" / "character")
    assert character.home == "https://example.com/ollie" and len(character.references) == 2
    assert character.default_collection == NEW[:8]
    steps = re.findall(r"^  \d\. (.*)", said, re.M)
    assert len(steps) == 3 and "make setup" in steps[0]


def test_options_alone_ask_nothing_but_the_yes(engine, picture, tmp_path):
    options = ["--name", "ollie", "--description", "a round blue owl", "--picture", picture]
    code, said, _ = command(engine, tmp_path / "a", *options)
    assert code == 2 and "add --yes" in said and not (tmp_path / "a").exists()
    code, said, left = command(engine, tmp_path / "a", *options, answers=["y"])
    assert code == 0 and not left
    code, _, _ = command(engine, tmp_path / "b", *options, "--yes")
    assert code == 0 and not load_character(tmp_path / "b" / "character").collections
    code, said, _ = command(engine, tmp_path / "c", "--name", "ollie")
    assert code == 2 and "--picture are needed" in said


def test_a_wrong_answer_is_explained_and_asked_again(engine, picture, tmp_path):
    unit = NEW + NAMES[0]
    answers = ["", "ollie", "", "an owl", "nope.png", str(picture), unit, "", "ollie.com", "", "y"]
    code, said, left = command(engine, tmp_path / "o", answers=answers)
    assert code == 0 and not left, said
    for why in (
        "Give it a name",
        "in one line",
        "no picture at",
        f"policy ID is {NEW}",
        "web addr",
    ):
        assert why in said, why


@pytest.mark.parametrize("last", [["", "", ""], ["n"], [""]])
def test_nothing_is_written_without_a_yes(engine, picture, tmp_path, last):
    """Three wrong answers stop it, and the last question's default is no."""
    answers = last if len(last) == 3 else ["ollie", "an owl", str(picture), "", "", *last]
    before = sorted(p.name for p in tmp_path.iterdir())
    code, said, left = command(engine, tmp_path / "o", answers=answers)
    assert code == 1 and "Nothing written" in said and not left
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_a_failed_policy_lookup_says_it_can_wait(engine, picture, tmp_path):
    koios = FakeKoios(fail=RuntimeError("503"))
    answers = ["ollie", "an owl", str(picture), NEW, ""]
    code, said, _ = command(engine, tmp_path / "o", answers=answers, koios=koios)
    assert code == 2 and not (tmp_path / "o").exists()
    assert "Couldn't reach Koios" in said and "add it later" in said


def test_a_bad_folder_or_option_stops_before_any_question(engine, picture, tmp_path):
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "a").write_text("mine")
    code, said, _ = command(engine, tmp_path / "used", answers=[])
    assert code == 2 and "already has something" in said
    code, said, _ = command(engine, tmp_path / "o", "--name", "!", answers=[])
    assert code == 2 and "Give it a name" in said


# === fraug update ===


@pytest.fixture
def versions(engine, picture, tmp_path, monkeypatch):
    """A project made from v1, with a v2 of the engine fetched: one file changed, one added, one
    gone, a new engine folder, and another fraug in its own character/."""
    paths = 'ENGINE_PATHS = ("src", "tests", "Makefile", "pyproject.toml", "tools", "character")\n'
    (engine / "src" / "fraug" / "kit").mkdir()
    (engine / "src" / "fraug" / "kit" / "__init__.py").write_text(paths)
    sh(engine, "git", "add", "src/fraug/kit")
    sh(engine, "git", "commit", "-q", "-m", "v1 kit")
    project = tmp_path / "ollie"
    make_project(project, told(picture), source=engine)
    (engine / "src" / "fraug" / "a.py").write_text("2")
    (engine / "src" / "fraug" / "new.py").write_text("2")
    (engine / "tests" / "test_a.py").unlink()
    (engine / "tools").mkdir()
    (engine / "tools" / "t.sh").write_text("2")
    for theirs in ("character/character.toml", "character/new.webp", "README.md", "config.json"):
        (engine / theirs).write_text("fraug v2")
    sh(engine, "git", "add", "-A", "--", ".", ":!src/fraug/local-notes.txt")
    sh(engine, "git", "commit", "-q", "-m", "v2")
    sh(project, "git", "fetch", "-q", str(engine), "HEAD:refs/remotes/fraug/main")
    monkeypatch.setattr(updating, "_check_with_new_engine", lambda root: "")
    return project


def outside_git(project):
    return {f: (project / f).read_bytes() for f in listed(project) if not f.startswith(".git/")}


def test_an_update_replaces_the_engine_and_nothing_else(versions, capsys):
    before = outside_git(versions)
    assert kit.main(["update"], root=versions) == 0
    after = outside_git(versions)
    assert {f: after.get(f) for f in after | before if after.get(f) != before.get(f)} == {
        "src/fraug/a.py": b"2",
        "src/fraug/new.py": b"2",
        "tests/test_a.py": None,
        "tools/t.sh": b"2",
    }
    staged = sh(versions, "git", "status", "--porcelain").splitlines()
    assert len(staged) == 4 and all(line[1] == " " for line in staged)
    said = capsys.readouterr().out
    undo = re.search(r"Undo:   (git .*)", said)[1]
    sh(versions, *undo.split())
    assert outside_git(versions) == before and not sh(versions, "git", "status", "--porcelain")


def test_updating_twice_changes_nothing_more(versions, capsys):
    kit.main(["update"], root=versions)
    sh(versions, "git", "commit", "-q", "-m", "engine")
    assert kit.main(["update", "fraug/main"], root=versions) == 0
    assert "already the same" in capsys.readouterr().out


@pytest.mark.parametrize("path", ["src/fraug/a.py", "src/fraug/mine.py", "tools/t.sh"])
def test_your_own_changes_to_the_engine_stop_it(versions, path, capsys):
    (versions / path).parent.mkdir(exist_ok=True)
    (versions / path).write_text("mine")
    (versions / "character" / "rules.toml").write_text("changing this is fine")
    before = outside_git(versions)
    assert kit.main(["update"], root=versions) == 2
    said = capsys.readouterr().out
    assert "aren't committed" in said and "Nothing changed" in said
    assert path.split("/")[0] in said and "rules.toml" not in said
    assert outside_git(versions) == before


def test_a_version_that_isnt_there_or_isnt_fraug_is_refused(versions, engine, capsys):
    before = outside_git(versions)
    assert kit.main(["update", "fraug/nope"], root=versions) == 2
    assert "git fetch fraug" in capsys.readouterr().out
    sh(engine, "git", "rm", "-q", "-r", "src/fraug/kit")
    sh(engine, "git", "commit", "-q", "-m", "something else")
    sh(versions, "git", "fetch", "-q", str(engine), "HEAD:refs/remotes/other/main")
    assert kit.main(["update", "other/main"], root=versions) == 2
    assert "isn't a version of fraug" in capsys.readouterr().out
    assert outside_git(versions) == before


def test_it_says_when_the_new_engine_refuses_the_character(versions, capsys, monkeypatch):
    monkeypatch.setattr(updating, "_check_with_new_engine", lambda root: "rules.toml: general")
    assert kit.main(["update"], root=versions) == 1
    said = capsys.readouterr().out
    assert "finds problems in character/:\nrules.toml: general" in said and "Undo:" in said


def test_the_character_is_checked_by_the_projects_own_engine(tmp_path, picture):
    project = tmp_path / "real"
    make_project(project, told(picture))
    assert updating._check_with_new_engine(project) == ""
    (project / "character" / "rules.toml").write_text("general = 3")
    assert "rules.toml: general: must be a string" in updating._check_with_new_engine(project)
    (project / "src" / "fraug" / "character.py").write_text("raise SystemExit('newer engine')")
    assert "newer engine" in updating._check_with_new_engine(project)


# === fraug check-character ===


@pytest.fixture
def broken(tmp_path):
    return copy_character(tmp_path / "robot")


def test_the_check_command(broken, capsys):
    assert ready.main([str(ROBOT)]) == 0
    assert capsys.readouterr().out.startswith(f"{ROBOT} OK\n")
    toml = broken / "character.toml"
    toml.write_text(toml.read_text().replace('"fingerprint-only"', '"readable"'))
    assert ready.main([str(broken)]) == 1
    assert "naming" in capsys.readouterr().out


def test_a_new_project_is_told_what_to_do_before_publishing(engine, picture, tmp_path, capsys):
    make_project(tmp_path / "ollie", told(picture), source=engine)
    folder = tmp_path / "ollie" / "character"
    assert ready.main([str(folder)]) == 0
    out = capsys.readouterr().out
    assert len(ready.notes(load_character(folder))) == 3 and "Before you publish it:" in out
    for what in ("prompts.toml: still", "rules.toml: still", "no home"):
        assert what in out, what
    toml = folder / "character.toml"
    toml.write_text(toml.read_text().replace("a round blue owl", "a fat blue owl"))
    assert len(ready.notes(load_character(folder))) == 3  # a new description isn't a new prompt
    for file in ("prompts.toml", "rules.toml"):
        path = folder / file
        path.write_text(
            path.read_text().replace("Do not draw", "Never draw").replace("No text", "X")
        )
    toml.write_text(toml.read_text().replace('# home = "https://…"', 'home = "https://x.y/z"'))
    assert ready.notes(load_character(folder)) == []


def test_small_pictures_and_missing_reasons_are_notes(mascot, tmp_path):
    small = tmp_path / "small.png"
    small.write_bytes(png_bytes(size=(600, 300)))
    said = ready.notes(replace(mascot, references=(small,)))
    assert "refs/small.png: 600x300 is small; use at least 512 pixels" in said
    assert any("no redo reasons" in line for line in said)


def test_a_prompt_or_skill_that_cant_be_made_is_a_problem(broken):
    prompts, meta = broken / "prompts.toml", broken / "character.toml"
    good = prompts.read_text()
    prompts.write_text(good.replace("{last}", "{last:zz}") + "\nrefine = '{note!x}'\n")
    found = ready.problems(broken)
    assert len(found) == 2, found
    assert found[0].startswith("prompts.toml: pfp: can't be made")
    assert found[1].startswith("prompts.toml: refine: can't be made")
    prompts.write_text(good)
    meta.write_text(meta.read_text().replace("a small tin wind-up robot", "tin " * 300))
    [problem] = ready.problems(broken)
    assert problem.startswith("the chat skill: can't be made") and "Shorten description" in problem


# === the real engine's files ===


def test_every_tracked_file_is_the_engines_copied_once_or_this_projects_own():
    if not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    known = (*ENGINE_PATHS, *COPIED_ONCE, *OWN_PATHS)
    tracked = sh(ROOT, "git", "ls-files").splitlines()
    assert [f for f in tracked if f.split("/")[0] not in known] == []


def test_the_starter_says_nothing_of_another_character():
    files = [p for p in new.STARTER.rglob("*") if p.is_file() and p.suffix != ".pyc"]
    assert len(files) == 5
    for path in files:
        text = new.fill(path, "ollie", "a round blue owl")
        assert "<<" not in text and not re.search(r"asset1|https://github", text), path.name
        if path.suffix == ".toml":
            tomllib.loads(text)


def test_the_installed_package_carries_the_starter():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert data["tool"]["setuptools"]["package-data"]["fraug.kit"] == ["starter/**/*"]
    assert Path(new.STARTER / "character" / "prompts.toml").is_file()
