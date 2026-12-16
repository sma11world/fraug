"""make_project: a new project for a character, from a few answers. Free and offline."""

from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from fraug.character import check_character, skill_name
from fraug.kit import COPIED_ONCE, ENGINE_HOME, ENGINE_PATHS, REMOTE, ROOT, KitError, git
from fraug.sources.registry import Entry, write

STARTER = Path(__file__).parent / "starter"
MOST_PICTURES = 4
MAX_NAME, MAX_DESCRIPTION = 40, 200
MAX_SIDE = 2048  # pixels: more than the model looks at


@dataclass(frozen=True)
class Answers:
    """What a new character starts from, each already through its check_… function."""

    name: str
    description: str
    pictures: tuple[Path, ...]
    home: str = ""
    collection: tuple[Entry, list[dict]] | None = None  # its NFTs, already looked up


def check_name(text: str) -> str:
    name = _line(text)
    if not re.search(r"\w", name):
        raise KitError('Give it a name, like "robo".')
    if len(name) > MAX_NAME:
        raise KitError(f"That name has {len(name)} characters; use up to {MAX_NAME}.")
    return name


def check_description(text: str) -> str:
    words = _line(text).rstrip(".")
    if not words:
        raise KitError('Say what it is in one line, like "a small tin wind-up robot".')
    if len(words) > MAX_DESCRIPTION:
        raise KitError(f"That's {len(words)} characters; use up to {MAX_DESCRIPTION}.")
    return words


def check_pictures(paths: Sequence[str | Path]) -> tuple[Path, ...]:
    found = tuple(Path(p).expanduser().resolve() for p in paths)
    if not 1 <= len(found) <= MOST_PICTURES:
        raise KitError(f"Give 1 to {MOST_PICTURES} pictures of it.")
    for path in found:
        if not path.is_file():
            raise KitError(f"There is no picture at {path}.")
        try:
            with Image.open(path, formats=("PNG", "JPEG", "WEBP")) as image:
                image.load()
        except Exception as error:  # noqa: BLE001 - Pillow raises many kinds for a bad file
            raise KitError(f"{path.name} isn't a PNG, JPEG or WebP picture.") from error
    return found


def check_home(text: str) -> str:
    home = text.strip().rstrip("/")
    if home and not re.fullmatch(r"https?://\S+", home):
        raise KitError("Give a web address, like https://github.com/you/robo, or leave it out.")
    return home


def check_dest(dest: str | Path, source: Path = ROOT) -> Path:
    """Where the project goes: a folder that doesn't exist yet, or an empty one."""
    path = Path(dest).expanduser().resolve()
    if path.is_relative_to(Path(source).resolve()):
        raise KitError("That's inside this project. A new character gets a folder of its own.")
    if path.is_file() or (path.is_dir() and any(path.iterdir())):
        raise KitError(f"{path} already has something in it. Choose a new folder.")
    if not path.parent.is_dir():
        raise KitError(f"{path.parent} doesn't exist. Make it first, or choose another folder.")
    return path


def make_project(dest: Path, answers: Answers, *, source: Path = ROOT) -> str:
    """Make a new project at dest: the engine, the starter and the answers, in a git repo with
    one commit. Returns a note if git couldn't commit, else "".

    It's built next to dest and moved there when it's finished, so a failure leaves nothing."""
    dest = check_dest(dest, source)
    with tempfile.TemporaryDirectory(prefix=f".{dest.name}-", dir=dest.parent) as building:
        project = Path(building) / dest.name
        project.mkdir()
        _copy_engine(source, project)
        _write_starter(project, answers)
        if answers.collection:
            write(project, *answers.collection)
        problems = check_character(project / "character")
        if problems:
            raise KitError("The new character isn't valid:\n" + "\n".join(problems))
        note = _first_commit(project, answers.name)
        if dest.is_dir():
            dest.rmdir()  # check_dest: it's empty
        project.rename(dest)
    return note


def _line(text: str) -> str:
    """On one line, without control characters."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def _copy_engine(source: Path, project: Path) -> None:
    """The files git knows, as they are now. So never .env, data/, library/ or .venv/."""
    names = git(source, "ls-files", "-z", "--", *ENGINE_PATHS, *COPIED_ONCE).split("\0")
    for name in filter(None, names):
        if (source / name).is_file():
            (project / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, project / name)


def _write_starter(project: Path, answers: Answers) -> None:
    folder = project / "character"
    (folder / "refs").mkdir(parents=True)
    stem = skill_name(answers.name).removesuffix("skin").strip("-") or "character"
    names = [f"{stem}-{n}.png" for n in range(1, len(answers.pictures) + 1)]
    for path, name in zip(answers.pictures, names, strict=True):
        _save_picture(path, folder / "refs" / name)
    for path in sorted(p for p in STARTER.rglob("*") if p.suffix in (".toml", ".md", ".py")):
        rel = path.relative_to(STARTER)
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        text = fill(path, answers.name, answers.description)
        if rel.name == "character.toml":
            text = text.replace('"refs/…"', ", ".join(f'"refs/{name}"' for name in names))
            if answers.home:
                text = text.replace('# home = "https://…"', f"home = {_quoted(answers.home)}")
        (project / rel).write_text(text)


def fill(path: Path, name: str, description: str) -> str:
    """A starter file with <<name>> and <<description>> filled in, escaped for that file."""

    def escaped(text: str) -> str:
        if path.suffix == ".toml":
            text = _quoted(text)[1:-1]
        if path.name == "prompts.toml":  # where {…} is a placeholder
            text = text.replace("{", "{{").replace("}", "}}")
        return text

    text = path.read_text().replace("<<name>>", escaped(name))
    return text.replace("<<description>>", escaped(description))


def _quoted(text: str) -> str:
    """A TOML string. `_line` has already taken out everything else that needs escaping."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _save_picture(source: Path, out: Path) -> None:
    """As PNG, upright, and without what a phone writes into it (where it was taken)."""
    with Image.open(source) as image:
        upright = ImageOps.exif_transpose(image)
        profile = image.info.get("icc_profile")
        clean = upright.convert("RGBA" if upright.has_transparency_data else "RGB")
    clean.thumbnail((MAX_SIDE, MAX_SIDE))
    clean.info = {}
    clean.save(out, "PNG", icc_profile=profile, optimize=True)


def _first_commit(project: Path, name: str) -> str:
    git(project, "init", "-q", "-b", "main")
    git(project, "remote", "add", REMOTE, ENGINE_HOME)
    git(project, "add", "-A")
    try:
        message = f"{name}: a new character"
        git(project, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message)
    except KitError as error:
        return f"The files are staged but not committed. {error}"
    return ""
