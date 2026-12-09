"""The page's script must at least parse; a syntax error leaves the whole page blank."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parents[1] / "src" / "fraug" / "static" / "index.html"


def _node() -> str | None:
    found = shutil.which("node")
    if found:
        return found
    nvm = sorted(Path.home().glob(".nvm/versions/node/*/bin/node"))
    return str(nvm[-1]) if nvm else None


@pytest.mark.skipif(_node() is None, reason="node is not installed")
def test_page_script_parses(tmp_path):
    script = re.search(r"<script>(.*)</script>", PAGE.read_text(), re.S).group(1)
    path = tmp_path / "page.js"
    path.write_text(script)
    result = subprocess.run([_node(), "--check", str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
