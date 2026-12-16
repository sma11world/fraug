"""`python -m fraug <command>` (or `fraug <command>`): the one way to run fraug.

The Makefile, the README and chat apps name these commands, never a module path, so the code
behind a command can move without breaking anyone's setup. Arguments after the command are
passed on unchanged.
"""

import runpy
import sys

# command -> (module run as a script, arguments put in front of yours, one line of help)
COMMANDS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "run": (
        "fraug.surfaces.page",
        (),
        "the local page at http://127.0.0.1:8765 (paid only on click)",
    ),
    "mcp": ("fraug.surfaces.mcp", (), "the chat tools for Claude or any MCP client, on stdio"),
    "init": ("fraug.engine", ("init",), "your monthly cap and fal key (asks; stays local)"),
    "check-init": ("fraug.engine", ("check",), "say whether setup is finished"),
    "check-character": (
        "fraug.kit.ready",
        (),
        "what is wrong with character/ or missing",
    ),
    "collections": ("fraug.sources.registry", ("list",), "list the collections; * = active"),
    "add-collection": ("fraug.sources.registry", ("add",), "add an NFT collection (free lookup)"),
    "use-collection": ("fraug.sources.registry", ("use",), "switch the active collection"),
    "batch": ("fraug.surfaces.batch", (), "PAID: SKINs for N NFTs without one; stops at your cap"),
    "bakeoff": ("fraug.surfaces.bakeoff", (), "PAID: compare candidate models on samples/"),
    "teach": ("fraug.teach", (), "study a failing trait and propose a rule (free)"),
    "rules": ("fraug.teach", ("report",), "what keeps getting rejected -> playbook/report.md"),
    "prescreen": ("fraug.teach.prescreen", (), "Claude's first look at SKINs waiting for review"),
    "gallery": ("fraug.surfaces.publish", (), "share approved SKINs the gallery doesn't have"),
    "check-gallery": ("fraug.gallery", ("check",), "what CI checks on every pull request"),
    "fingerprints": ("fraug.gallery", ("fingerprints",), "the collection's fingerprints file"),
    "skill": ("fraug.skill", (), "write the chat skill made from character/"),
    "new-character": ("fraug.kit", ("new",), "a new project for a character of your own (free)"),
    "update": ("fraug.kit", ("update",), "take the engine of a newer fraug; character/ stays"),
}


def usage() -> str:
    width = max(map(len, COMMANDS))
    lines = [f"  {name:<{width}}  {help_}" for name, (_, _, help_) in COMMANDS.items()]
    return "usage: fraug <command> [arguments]\n\ncommands:\n" + "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(usage())
        return 0
    name, rest = argv[0], argv[1:]
    if name not in COMMANDS:
        print(f"fraug: no command {name!r}.\n\n{usage()}", file=sys.stderr)
        return 2
    module, before, _ = COMMANDS[name]
    sys.argv = [f"fraug {name}", *before, *rest]
    runpy.run_module(module, run_name="__main__")  # keeps argv[0], so usage says "fraug …"
    return 0


if __name__ == "__main__":
    sys.exit(main())
