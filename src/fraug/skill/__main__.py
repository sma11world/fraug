"""fraug skill: write the chat skill made from character/. Free and offline.

It writes to a folder (default: next to this one, named like the skill) and never commits.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fraug.character import ROOT, CharacterError, load_character
from fraug.skill import build
from fraug.skill.export import NotASkill, stale, write


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        prog="fraug skill",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("dest", type=Path, nargs="?", help="default: ../<the skill's name>")
    parser.add_argument(
        "--check", action="store_true", help="write nothing; exit 1 if the folder is out of date"
    )
    args = parser.parse_args(argv)
    try:
        character = load_character(root / "character")
        files = build(character)
        dest = args.dest or root.parent / character.skill.name
        changes = stale(files, dest) if args.check else write(files, dest)
    except (CharacterError, NotASkill, ValueError) as error:
        print(f"Nothing was written. {error}", file=sys.stderr)
        return 1
    print(
        "\n".join(
            [
                *changes,
                f"{dest}: {len(changes) or 'nothing'} {'out of date' if args.check else 'changed'}",
            ]
        )
    )
    return 1 if args.check and changes else 0


if __name__ == "__main__":
    sys.exit(main())
