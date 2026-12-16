"""make test-kit: make two new projects, one with an NFT collection and one without, and run each
one's own lint, tests and checks. Free and offline; the projects go in a temporary folder.

It isn't part of `make test`, because each project has that too: they'd make projects without end.
"""

import os
import subprocess
import sys
import tempfile
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))

from fraug.kit.__main__ import new_character  # noqa: E402
from fraug.sources.cardano import fingerprint  # noqa: E402

POLICY = "cd" * 28
NAMES = ("546f7931", "546f7932", "546f7933")


def chain(url, params=None, json_body=None):
    """A made-up collection of three NFTs."""
    rows = [{"asset_name": n, "fingerprint": fingerprint(POLICY, n)} for n in NAMES]
    return rows if not int(params["offset"]) else []


def make(dest: Path, policy: str) -> None:
    picture = ROOT / "tests" / "fixtures" / "characters" / "mascot" / "refs" / "mascot.png"
    answers = Namespace(
        dir=dest,
        name="ollie",
        description="a round blue owl",
        picture=[picture],
        policy=policy,
        home="",
        yes=True,
    )
    if new_character(answers, ask=None, say=print, get_json=chain):
        sys.exit(f"{dest.name}: not made")


def run(project: Path) -> None:
    """Its own checks, with its own code (PYTHONPATH) and this machine's packages."""
    (project / ".venv").symlink_to(Path(sys.prefix))
    env = {**os.environ, "PYTHONPATH": str(project / "src")}
    steps = ["check-character", "lint", "test", "check-gallery"]
    if subprocess.run(["make", "-s", *steps], cwd=project, env=env).returncode:
        sys.exit(f"{project.name}: a new project doesn't pass its own checks")


def main() -> None:
    for who in ("AUTHOR", "COMMITTER"):
        os.environ.setdefault(f"GIT_{who}_NAME", "test-kit")
        os.environ.setdefault(f"GIT_{who}_EMAIL", "test-kit@example.invalid")
    with tempfile.TemporaryDirectory() as folder:
        for name, policy in (("no-collection", ""), ("with-collection", POLICY)):
            print(f"\n=== {name}", flush=True)
            make(Path(folder) / name, policy)
            run(Path(folder) / name)
    print("\nBoth new projects pass their own checks.")


if __name__ == "__main__":
    main()
