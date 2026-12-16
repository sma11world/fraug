"""docs/ and a new project's README name only commands, options, files and links that exist. The
guides are part of the engine, so they hold for every character."""

import re
import subprocess
import sys
from functools import cache
from pathlib import Path

import pytest
from test_skill import LOCAL, ROOT, code, unknown_calls

from fraug.character import load_default
from fraug.kit.new import STARTER, fill

DOCS = sorted((ROOT / "docs").glob("*.md"))
# The files of a character (spec/SPEC-pack-format.md). Many are optional, so they're not looked up.
PACK = {"character.toml", "prompts.toml", "rules.toml", "refs", "skill", "collections", "tests"}


def anchors(page: Path) -> set[str]:
    """GitHub's name for each heading."""
    heads = re.findall(r"^#+ (.*)$", page.read_text(), re.M)
    return {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in heads}


@cache
def help_of(command: str) -> str:
    argv = [sys.executable, "-m", "fraug", *command.split(), "--help"]
    return subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=60).stdout


def check(page: Path, text: str, at: Path) -> list[str]:
    """What this page, standing in folder `at`, names that isn't there."""
    character, wrong = load_default(), []
    for piece in code(text):
        wrong += unknown_calls(piece, character)
        for command, rest in re.findall(r"(?:bin/|^)fraug ((?:teach )?[a-z-]+)([^#]*)", piece):
            for option in re.findall(r"--[a-z-]+", re.sub(r'"[^"]*"', "", rest)):
                if option not in help_of(command):
                    wrong.append(f"fraug {command} {option}")
        for name in re.findall(r"(?:^| )([A-Z]+)=", piece) if piece.startswith("make ") else ():
            if f"$({name})" not in (ROOT / "Makefile").read_text():
                wrong.append(f"{piece}: {name}=")
        if re.fullmatch(r"(src|tests|docs|character|data|library|playbook|collection)/\S*", piece):
            local = any(piece == p or p[-1] == "/" and piece.startswith(p) for p in LOCAL)
            head, _, rest = piece.partition("/")
            known = rest.split("/")[0] in PACK | {""} if head == "character" else False
            if not (local or known or (ROOT / piece).exists()):
                wrong.append(piece)
    for link in re.findall(r"\]\((?!https?:)([^)]+)\)", text):
        file, _, anchor = link.partition("#")
        target = at / file if file else page
        if not target.exists() or anchor and anchor not in anchors(target):
            wrong.append(f"link to {link}")
    return wrong


@pytest.mark.parametrize("page", DOCS, ids=lambda p: p.name)
def test_everything_a_page_names_exists(page):
    assert check(page, page.read_text(), page.parent) == []


def test_everything_a_new_projects_readme_names_exists():
    readme = STARTER / "README.md"
    assert check(readme, fill(readme, "ollie", "a round blue owl"), ROOT) == []


@pytest.mark.parametrize(
    "made_up",
    [
        "`fraug fly`",
        "`.venv/bin/fraug init --limit 3`",
        "`make fly`",
        "`make init LIMIT=3`",
        "`src/fraug/nothing.py`",
        "`character/rulez.toml`",
        "`fly(asset)`",
        "[x](nothing.md)",
        "[x](running.md#nothing)",
    ],
)
def test_a_made_up_name_is_found(made_up):
    page = ROOT / "docs" / "README.md"
    assert len(check(page, made_up, page.parent)) == 1


def test_every_guide_is_listed():
    index = (ROOT / "docs" / "README.md").read_text()
    assert [p.name for p in DOCS if p.name != "README.md" and f"]({p.name})" not in index] == []


def test_the_guide_says_what_costs_money_before_it_does():
    guide = (ROOT / "docs" / "your-own-character.md").read_text()
    steps = re.findall(r"^## (\d)\. .*\((.+)\)$", guide, re.M)
    assert [n for n, _ in steps] == list("1234567")
    for n, cost in steps:
        assert (cost == "free") == (n in "1257"), (n, cost)


def test_the_guide_lists_every_key_of_a_character():
    from fraug.character import _CHARACTER_KEYS, _PROMPT_KEYS, _RULES_KEYS

    guide = (ROOT / "docs" / "your-own-character.md").read_text()
    said = " ".join(code(guide))
    keys = [*_CHARACTER_KEYS, *_PROMPT_KEYS, *_RULES_KEYS]
    assert [k for k in keys if k not in said and k not in ("schema", "naming")] == []
