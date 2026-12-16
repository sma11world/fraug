"""Your own character: make a project for it, and bring in engine improvements later.

    new.py       make_project: the engine's files plus starter/, as a new git repo
    ready.py     what is wrong with a character, and what it's still missing
    update.py    replace the engine's files with another version's
    starter/     what a new character starts with

A project has two kinds of files. The engine's are the same in every project, and
`fraug update` replaces them. The rest are the character's, and no update touches them.
Spec: spec/SPEC-fork-kit.md.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# Where the engine lives; the `fraug` git remote of every new project.
ENGINE_HOME = "https://github.com/sma11world/fraug.git"
REMOTE = "fraug"

# The engine: in every project, and replaced by `fraug update`.
ENGINE_PATHS = ("src", "tests", "docs", "Makefile", "pyproject.toml", ".github")
# Copied into a new project once. After that they're the project's own.
COPIED_ONCE = ("config.json", ".gitignore", ".env.example", "LICENSE")
# This project's own: never copied. A new project gets its own from starter/.
OWN_PATHS = ("character", "README.md", "SPEC.md", "spec", "tasks", "LICENSE-ART.md")


class KitError(ValueError):
    """Something to fix first; the message says what. Nothing was changed."""


def git(folder: Path, *args: str, check: bool = True) -> str:
    """Run git in this folder's repo, whatever repo the environment points at."""
    ours = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")
    done = subprocess.run(
        ["git", *args],
        cwd=folder,
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k not in ours},
    )
    if check and done.returncode:
        raise KitError(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()}")
    return done.stdout
