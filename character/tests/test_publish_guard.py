"""Nothing published may name the NFT collection, its creators or private people and places.

The banned words are kept as SHA-256 prefixes, so this file doesn't spell them out either.
Every word (lowercase letters and digits) in every tracked text file and file name, and in the
exported skill, is hashed and compared.
"""

import hashlib
import re
import subprocess

import pytest

from fraug.character import ROOT, load_default
from fraug.skill import build

BANNED = {
    "10432e0277641a4f",
    "518f7118e974a6d7",
    "878c990c09ec84a9",
    "fc51faad8db3c20e",
    "2c6317e734de20c5",
    "85c4dbc0f82529d7",
    "8ab30177737b9359",
    "2d39bd7eaf3bceda",
    "75a601accb6a6b0a",
}
BINARY = {".png", ".webp", ".jpg", ".jpeg", ".gif", ".zip"}


def banned_words(text: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {w for w in words if hashlib.sha256(w.encode()).hexdigest()[:16] in BANNED}


def tracked_files():
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [ROOT / name for name in out.decode().split("\0") if name]


def test_the_guard_catches_a_banned_word():
    word = bytes.fromhex("4f6e65736965").decode()  # hex, so the word isn't written here
    assert banned_words(f"a {word} figure") and not banned_words("a fraug figure")


def test_no_tracked_file_or_name_holds_a_banned_word():
    hits = []
    for path in tracked_files():
        rel = path.relative_to(ROOT).as_posix()
        if banned_words(rel):
            hits.append(f"{rel}: in the file name")
        if path.suffix.lower() in BINARY or not path.is_file():
            continue
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            if banned_words(line):
                hits.append(f"{rel}:{number}")
    assert hits == []


def test_the_skill_holds_no_banned_word():
    for name, data in build(load_default()).items():
        assert not banned_words(name), name
        if name.endswith(".md"):
            assert not banned_words(data.decode()), name
