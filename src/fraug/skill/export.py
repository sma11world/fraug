"""Putting the built skill in a folder, usually a clone of the repo it's published from."""

from __future__ import annotations

import os
import re
from pathlib import Path

OWNED = ("SKILL.md", "README.md", "references", "assets")  # everything else there is left alone
# What a new repo may hold before its first export.
NEW_REPO = {".git", ".gitignore", ".gitattributes", "README.md", "LICENSE", "LICENSE-ART.md"}


class NotASkill(Exception):
    """The folder holds something else, so nothing was written."""


def stale(files: dict[str, bytes], dest: Path) -> list[str]:
    """What write() would change in dest, as 'path: missing', 'out of date' or 'left over'."""
    dest = Path(dest)
    found = []
    for name, data in files.items():
        path = dest / name
        if not path.is_file():
            found.append(f"{name}: missing")
        elif path.read_bytes() != data:
            found.append(f"{name}: out of date")
    found += [f"{name}: left over" for name in _present(dest) if name not in files]
    return sorted(found)


def write(files: dict[str, bytes], dest: Path) -> list[str]:
    """Make dest hold exactly this skill, and return what changed. Raises NotASkill, changing
    nothing, unless dest is missing, new or already a skill of the same name."""
    dest = Path(dest)
    _check(files, dest)
    changes = stale(files, dest)
    for name in (change.rsplit(": ", 1)[0] for change in changes):
        path = dest / name
        if name not in files:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_name(f".{path.name}.new")
        new.write_bytes(files[name])
        os.replace(new, path)
    return changes


def _present(dest: Path) -> list[str]:
    """The skill's own files in dest now (hidden ones, like .DS_Store, are nobody's)."""
    paths = [p for own in OWNED for p in ((dest / own), *(dest / own).rglob("*"))]
    files = (p.relative_to(dest) for p in paths if p.is_file())
    return [p.as_posix() for p in files if not any(part.startswith(".") for part in p.parts)]


def _name(skill_file: bytes) -> str | None:
    """The name in a SKILL.md's header."""
    head = skill_file.decode(errors="replace").split("---", 2)
    match = re.search(r"^name: *[\"']?([\w-]+)", head[1], re.M) if len(head) == 3 else None
    return match[1] if match else None


def _check(files: dict[str, bytes], dest: Path) -> None:
    if not dest.exists():
        return
    if not dest.is_dir():
        raise NotASkill(f"{dest} is a file.")
    for own in OWNED:
        if (dest / own).is_symlink():
            raise NotASkill(f"{dest / own} is a link to another place.")
    ours, skill_file = _name(files["SKILL.md"]), dest / "SKILL.md"
    if skill_file.is_file():
        theirs = _name(skill_file.read_bytes())
        if theirs != ours:
            raise NotASkill(f"{dest} holds another skill, {theirs or 'with no name'}, not {ours}.")
        return
    others = sorted(p.name for p in dest.iterdir() if p.name not in {*NEW_REPO, ".DS_Store"})
    if others:
        raise NotASkill(f"{dest} isn't a skill's folder: it has {', '.join(others[:4])}.")
