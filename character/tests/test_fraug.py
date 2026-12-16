"""What fraug itself says and is. Another character has its own tests here, or none."""

import re
from pathlib import Path

import pytest

from fraug.character import Source, check_character, load_default
from fraug.kit import ready
from fraug.sources.cardano import fingerprint

CHARACTER = Path(__file__).resolve().parents[1]


def test_fraugs_first_collection_says_where_it_lives():
    source = load_default().collections["e97a1fdf"].source
    assert source == Source(chain="cardano", assets=3332, added="2026-12-09")


def test_fraugs_words_are_the_ones_the_page_and_chat_showed():
    """Moved verbatim: the fix texts from the previous rules.toml, and the labels, quick note,
    plain words and colour from the page and chat code they leave."""
    import re
    import subprocess
    import tomllib

    repo = Path(__file__).resolve().parents[2]
    fraug = load_default()
    known = subprocess.run(["git", "cat-file", "-e", "384a543"], cwd=repo, capture_output=True)
    if known.returncode:  # history from before the move isn't here (V2 cutover squashes it)
        pytest.skip("the commit the words moved from isn't in this clone")

    def at(commit, path):
        return subprocess.run(
            ["git", "show", f"{commit}:{path}"],
            cwd=repo,
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    before = tomllib.loads(at("384a543", "character/rules.toml"))["reasons"]
    assert {k: r.fix for k, r in fraug.reasons.items()} == before
    html = at("384a543", "src/fraug/static/index.html")
    chips = re.findall(r'<button data-r="(\w+)">([^<]+)</button>', html)
    assert [(k, r.label.replace("&", "&amp;")) for k, r in fraug.reasons.items()] == chips
    more = re.search(r"const MORE_FROG =\n([\s\S]*?);\n", html).group(1)
    text = "".join(re.findall(r'"(.*?)"', more))
    assert fraug.quick_notes[0].text == text and fraug.quick_notes[0].label == "More frog"
    assert f"<strong>{fraug.plain}</strong>" in html
    assert f"--frog: {fraug.accent};" in html
    assert fraug.home in at("384a543", "src/fraug/mcp_server.py")


def test_fraugs_skill_words():
    skill = load_default().skill
    assert (skill.name, skill.home.rsplit("/", 1)[1]) == ("fraug-skin", "fraug-skin")
    assert skill.about and skill.reviewing and skill.history and len(skill.examples) == 8


def test_the_first_collections_fingerprints_match_the_chain():
    policy = load_default().collections["e97a1fdf"].policy
    known = {
        "4f6e657369655f3030303233": "asset1l53rz8mh9f7wt2jrt78kxeppgp3gh3cnrmjcrl",
        "4f6e657369655f3030303236": "asset17dsp3unrx8ntllqa38rr3gm9xnvcmxhdqyg28k",
    }
    for name, expected in known.items():
        assert fingerprint(policy, name) == expected


def test_the_repos_character_is_valid():
    assert check_character(CHARACTER) == []
    assert ready.problems(CHARACTER) == ready.notes(load_default()) == []


def test_everything_the_readme_names_exists():
    from test_docs import check

    readme = CHARACTER.parent / "README.md"
    assert check(readme, readme.read_text(), readme.parent) == []
    stale = re.findall(r"-m fraug\.\w+", readme.read_text())
    assert stale == ["-m fraug.mcp_server"]  # named once, as what older setups must replace
