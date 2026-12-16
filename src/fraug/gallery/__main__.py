"""fraug check-gallery | fingerprints. Free and offline."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from fraug.gallery import ROOT, check_all, write_fingerprints
from fraug.gallery.check import lost_and_changed


def say(level: str, path: str, message: str) -> None:
    """One line, which GitHub shows on the file itself in a pull request."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        print(f"::{level} file={path}::{message}")
    else:
        print(f"{level}: {path}: {message}")


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="what CI checks, for every collection")
    check.add_argument(
        "--against", metavar="REF", help="also check that no SKIN in this git version is lost"
    )
    sub.add_parser("fingerprints", help="the active collection's index -> its fingerprints.txt")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems, lost = check_all(root), []
        if args.against:
            try:
                lost, changed = lost_and_changed(root, args.against)
            except ValueError as error:
                print(error)
                return 1
            for skin in changed:
                say("warning", skin.path, "replaces an existing SKIN; say why in the PR")
            for skin in lost:
                say("error", skin.path, "this SKIN is gone; SKINs are never deleted")
            print(f"against {args.against}: {len(lost)} lost, {len(changed)} replaced")
        for line in problems:
            print(line)
        count = len(problems) + len(lost)
        print(f"{count} problem(s)" if count else "gallery OK")
        return 1 if count else 0

    from fraug.sources.registry import StepError, active, make_active_collection

    try:
        entry = active(root)
    except StepError as error:
        print(f"fraug fingerprints: {error}")
        return 1
    assets = make_active_collection(root).index()
    out = write_fingerprints(assets, entry.gallery(root).fingerprints_file)
    print(f"{len(assets)} fingerprints -> {out.relative_to(root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
