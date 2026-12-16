"""`python -m fraug <command>`: the one entry point the Makefile, README and chat apps name."""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

from fraug.__main__ import COMMANDS, main, usage

REPO = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", sorted(COMMANDS))
def test_every_command_runs_a_module_that_exists(name):
    module = COMMANDS[name][0]
    spec = importlib.util.find_spec(module)
    assert spec is not None, f"{name} -> {module} is missing"
    if spec.submodule_search_locations:  # a package runs its __main__
        assert importlib.util.find_spec(module + ".__main__"), f"{module} has no __main__"


def test_help_lists_every_command(capsys):
    assert main(["--help"]) == 0
    out = capsys.readouterr().out
    assert all(f"  {name} " in out for name in COMMANDS)


def test_an_unknown_command_is_refused_with_the_list(capsys):
    assert main(["fraugify-everything"]) == 2
    err = capsys.readouterr().err
    assert "no command 'fraugify-everything'" in err and "check-init" in err


def test_the_makefile_only_uses_fraug_commands():
    makefile = (REPO / "Makefile").read_text()
    used = re.findall(r"\$\(PY\) -m (\S+)(?: (\S+))?", makefile)
    assert used, "no python commands found in the Makefile"
    for module, command in used:
        assert module == "fraug", f"Makefile runs {module} directly"
        assert command in COMMANDS, f"Makefile runs an unknown command {command!r}"


def test_the_guides_name_commands_not_modules():
    for page in (REPO / "docs").glob("*.md"):
        assert not re.search(r"-m fraug\.\w+", page.read_text()), page.name


def test_the_command_runs_end_to_end_without_spending():
    done = subprocess.run(
        [sys.executable, "-m", "fraug", "check-character"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0 and "OK" in done.stdout
    assert "RuntimeWarning" not in done.stderr
    assert usage().startswith("usage: fraug <command>")


@pytest.mark.parametrize(
    "command", ["rules", "prescreen", "gallery", "check-gallery", "fingerprints"]
)
def test_help_only_prints_help(command):
    report = REPO / "playbook" / "report.md"
    before = report.read_bytes() if report.exists() else None
    done = subprocess.run(
        [sys.executable, "-m", "fraug", command, "--help"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0 and "usage: fraug" in done.stdout and not done.stderr
    assert (report.read_bytes() if report.exists() else None) == before
