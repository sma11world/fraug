"""fraug check-character: what is wrong with character/, and what it's still missing.

A problem stops the tool, so it fails. A note doesn't: the character works, and the note says
what to do before publishing it. Free and offline.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from fraug.character import DEFAULT_DIR, Character, check_character, load_character
from fraug.engine.prompts import build_mutation_prompt, build_prompt, build_refine_prompt
from fraug.kit.new import STARTER
from fraug.skill import build

SMALLEST = 512  # pixels: below this the model can't see what must stay the same


def problems(folder: Path) -> list[str]:
    """Everything that stops it, as 'file: what'. The files first; if they're fine, every prompt
    and the chat skill are built too."""
    found = check_character(folder)
    if found:
        return found
    character = load_character(folder)
    prompt = {"character": character, "note": "a note", "reference_count": 1}
    makers: list[tuple[str, Callable[[], object]]] = [
        ("prompts.toml: pfp", lambda: build_mutation_prompt(**prompt, traits=["Hat"], seed="a")),
        ("prompts.toml: meme", lambda: build_prompt(**prompt)),
        ("prompts.toml: meme_chosen", lambda: build_prompt(**prompt, chosen=True)),
        ("prompts.toml: refine", lambda: build_refine_prompt(character=character, note="a note")),
        ("the chat skill", lambda: build(character)),  # holds the pfp prompt, so it comes last
    ]
    for what, make in makers:
        if found and what == "the chat skill":
            break
        try:
            make()
        except Exception as error:  # noqa: BLE001 - whatever the files hold, say it plainly
            found.append(f"{what}: can't be made: {error}")
    return found


def notes(character: Character) -> list[str]:
    """What works but should be better before others use it."""
    said = []
    for path in character.references:
        with Image.open(path) as image:
            if min(image.size) < SMALLEST:
                size = f"{image.width}x{image.height}"
                said.append(f"refs/{path.name}: {size} is small; use at least {SMALLEST} pixels")
    if _is_starter(character.templates.pfp, "prompts.toml", "pfp"):
        said.append("prompts.toml: still the starter's; say what must never change about it")
    if _is_starter(character.general, "rules.toml", "general"):
        said.append("rules.toml: still the starter's rules; add one when something keeps failing")
    if not character.reasons:
        said.append("rules.toml: no redo reasons, so reviewing can only use notes")
    if not character.home:
        said.append("character.toml: no home, so chat can't say where the project is")
    return said


def _is_starter(text: str, file: str, key: str) -> bool:
    """Whether this is still the starter's wording, whatever name is filled in."""
    written = tomllib.loads((STARTER / "character" / file).read_text())[key]
    anything = re.sub(r"<<\w+>>", ".+?", re.escape(written))
    return re.fullmatch(anything, text, re.DOTALL) is not None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dir", nargs="?", type=Path, default=DEFAULT_DIR)
    folder = parser.parse_args(argv).dir
    found = problems(folder)
    for problem in found:
        print(problem)
    if found:
        print(f"{folder}: {len(found)} problem(s)", file=sys.stderr)
        return 1
    print(f"{folder} OK")
    said = notes(load_character(folder))
    if said:
        print("Before you publish it:")
    for note in said:
        print(f"  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
