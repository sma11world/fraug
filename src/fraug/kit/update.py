"""update: another version's engine in this project. The character is never touched.

Not a merge: merging two projects with different characters mixes the characters without a
word. The engine's files become exactly that version's, staged for you to look at and commit.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from fraug.kit import COPIED_ONCE, ENGINE_PATHS, OWN_PATHS, KitError, git

_LIST = "src/fraug/kit/__init__.py"  # where a version says which files are its engine


@dataclass(frozen=True)
class Updated:
    changed: tuple[str, ...]  # the engine files that differ now, staged
    paths: tuple[str, ...]  # the engine paths that were replaced
    problems: str  # what the new engine says is wrong with the character; "" if nothing


def update(root: Path, ref: str) -> Updated:
    """Replace the engine's files with the ones in `ref`, a git version like fraug/main. Raises
    KitError, changing nothing, if it can't."""
    root = Path(root)
    version = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False)
    version = version.strip()
    if not version:
        raise KitError(f"This project has no version {ref}. Run `git fetch fraug` first.")
    wanted = _engine_paths(root, version)
    if wanted is None:
        raise KitError(f"{ref} isn't a version of fraug this can update to.")
    tracked = git(root, "ls-files", "-z", "--", *wanted).split("\0")
    theirs = git(root, "ls-tree", "-r", "-z", "--name-only", version, "--", *wanted).split("\0")
    there = {name.split("/")[0] for name in filter(None, [*tracked, *theirs])}
    paths = tuple(path for path in wanted if path in there)
    dirty = git(root, "status", "--porcelain", "--", *paths).rstrip()
    if dirty:
        raise KitError(
            f"These engine files have changes of yours that aren't committed:\n{dirty}\n"
            "Commit or undo them first; an update would lose them."
        )
    git(root, "restore", "--source", version, "--staged", "--worktree", "--", *paths)
    changed = git(root, "diff", "--cached", "--name-only", "-z", "--", *paths).split("\0")
    changed = tuple(filter(None, changed))
    return Updated(changed, paths, _check_with_new_engine(root) if changed else "")


def _engine_paths(root: Path, version: str) -> tuple[str, ...] | None:
    """This version's engine paths and that one's, in case it has more or fewer. Never a path
    that is the project's own. None if it isn't a version of fraug."""
    text = git(root, "show", f"{version}:{_LIST}", check=False)
    for node in ast.parse(text).body if text else ():
        if isinstance(node, ast.Assign) and ast.unparse(node.targets[0]) == "ENGINE_PATHS":
            theirs = ast.literal_eval(node.value)
            ours = {*OWN_PATHS, *COPIED_ONCE}
            return tuple(p for p in dict.fromkeys((*ENGINE_PATHS, *theirs)) if p not in ours)
    return None


def _check_with_new_engine(root: Path) -> str:
    """In a new process: this one still runs the old engine."""
    done = subprocess.run(
        [sys.executable, "-m", "fraug", "check-character"],
        cwd=root,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(root / "src")},
    )
    return "" if done.returncode == 0 else (done.stdout + done.stderr).strip()
