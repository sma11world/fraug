"""fraug new-character | update. Both are free; neither makes a picture."""

from __future__ import annotations

import argparse
import shlex
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fraug.kit import REMOTE, ROOT, KitError, new
from fraug.kit.update import Updated, update
from fraug.sources.registry import Entry, StepError, fetch_assets, read_policy, slug_for

MAX_TRIES = 3


class Stopped(Exception):
    """The person gave up, or ran out of tries."""


def new_character(
    args: argparse.Namespace,
    *,
    ask: Callable[[str], str] | None,
    say: Callable[[str], None],
    get_json,
    source: Path = ROOT,
    today: date | None = None,
) -> int:
    """The questions, the summary, a yes, and the project. Returns an exit code.

    An answer given as an option is checked and not asked. ask=None: there's nobody to ask."""

    def answer(given, question: str, check: Callable, *, needed: bool = True):
        if given:
            return check(given)
        if not needed and (ask is None or scripted):
            return check("")
        if ask is None:
            raise KitError("--name, --description and --picture are needed.")
        for _ in range(MAX_TRIES):
            try:
                return check(ask(question))
            except ValueError as error:
                say(str(error))
        raise Stopped

    def dragged(line) -> tuple[Path, ...]:
        """Paths as typed or dragged into a terminal, which quotes the spaces."""
        return new.check_pictures(shlex.split(line) if isinstance(line, str) else line)

    def policy(text: str) -> str:
        if not text.strip():
            return ""
        found, from_unit = read_policy(text)
        if from_unit:
            raise KitError(f"That's one NFT's ID. Its policy ID is {found}: give that.")
        return found

    scripted = bool(args.name and args.description and args.picture)
    try:
        dest = new.check_dest(args.dir, source)
        name = answer(args.name, 'Its name, like "robo": ', new.check_name)
        description = answer(
            args.description,
            f'{name} is … (one line, like "a small tin wind-up robot"): ',
            new.check_description,
        )
        pictures = answer(args.picture, "1 to 4 pictures of it (type or drag paths): ", dragged)
        policy_id = answer(
            args.policy,
            "Policy ID of its Cardano NFTs (Enter: none yet): ",
            policy,
            needed=False,
        )
        home = answer(
            args.home, "Where you'll publish it (Enter: not yet): ", new.check_home, needed=False
        )
        collection = None
        if policy_id:
            say("Checking the policy on-chain (Koios, read-only)…")
            try:
                rows = fetch_assets(policy_id, get_json=get_json)
            except StepError as error:
                say(
                    f"{error}\nNothing written. You can leave the policy out, and add it later in "
                    "the new project with `fraug add-collection`."
                )
                return 2
            added = (today or date.today()).isoformat()
            collection = Entry(policy_id, slug_for(policy_id), len(rows), added), rows

        say(summary(dest, name, description, pictures, home, collection))
        if not args.yes:
            if ask is None:
                say("Nothing written: add --yes to make it.")
                return 2
            if ask("Make it? [y/N] ").strip().lower() not in ("y", "yes"):
                say("Nothing written.")
                return 1
        answers = new.Answers(name, description, pictures, home, collection)
        note = new.make_project(dest, answers, source=source)
    except (Stopped, EOFError, KeyboardInterrupt):
        say("\nStopped. Nothing written.")
        return 1
    except (ValueError, OSError) as error:
        say(f"{error}\nNothing written.")
        return 2
    say(f"Made {dest}.{' ' + note if note else ''}\n{next_steps(dest)}")
    return 0


def summary(dest: Path, name: str, description: str, pictures, home: str, collection) -> str:
    nfts = f"{collection[0].assets:,} under policy {collection[0].short}" if collection else "none"
    return (
        f"\nName:      {name}, {description}\n"
        f"Pictures:  {', '.join(p.name for p in pictures)} (copied)\n"
        f"NFTs:      {nfts}\n"
        f"Published: {home or 'not yet'}\n"
        f"Writes:    {dest}, a new git project with the engine and this character\n"
    )


def next_steps(dest: Path) -> str:
    return (
        "Next:\n"
        f"  1. cd {shlex.quote(str(dest))} && make setup\n"
        "  2. .venv/bin/fraug init --cap 20   (your monthly limit in dollars, and your fal key)\n"
        "  3. .venv/bin/fraug run             (nothing is paid until you press a button)\n"
        "docs/your-own-character.md goes on from there."
    )


def update_engine(ref: str, *, say: Callable[[str], None], root: Path) -> int:
    try:
        done = update(root, ref)
    except KitError as error:
        say(f"{error}\nNothing changed.")
        return 2
    if not done.changed:
        say(f"The engine is already the same as {ref}.")
        return 0
    say(
        f"{len(done.changed)} engine file(s) are now {ref}'s, staged but not committed. Your "
        "character is untouched.\n"
        "  Look:   git diff --cached --stat\n"
        + ("  Then:   make setup (its packages may have changed)\n" * _needs_setup(done))
        + "  Check:  make test\n"
        "  Keep:   git commit\n"
        f"  Undo:   git restore --source HEAD --staged --worktree {' '.join(done.paths)}"
    )
    if done.problems:
        say(f"\nThe new engine finds problems in character/:\n{done.problems}")
        return 1
    return 0


def _needs_setup(done: Updated) -> bool:
    return "pyproject.toml" in done.changed


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser(
        "new", help="a new project for your own character (asks what it isn't given)"
    )
    make.add_argument("dir", help="the new folder, like ../robo")
    make.add_argument("--name")
    make.add_argument("--description", help='one line, like "a small tin wind-up robot"')
    make.add_argument(
        "--picture", action="append", metavar="FILE", help="PNG, JPEG or WebP; up to 4 times"
    )
    make.add_argument("--policy", help="the Cardano policy ID of its NFTs (can be added later)")
    make.add_argument("--home", metavar="URL", help="where you'll publish the project")
    make.add_argument("--yes", action="store_true", help="don't ask before writing")
    newer = sub.add_parser("update", help="this project's engine becomes another version's")
    newer.add_argument(
        "ref",
        nargs="?",
        default=f"{REMOTE}/main",
        help="a git version (default: %(default)s); run `git fetch fraug` first",
    )
    args = parser.parse_args(argv)
    if args.command == "update":
        return update_engine(args.ref, say=print, root=root)

    from fraug.sources.cardano import http_get_json

    ask = input if sys.stdin.isatty() else None
    return new_character(args, ask=ask, say=print, get_json=http_get_json, source=root)


if __name__ == "__main__":
    sys.exit(main())
