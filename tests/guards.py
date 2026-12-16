"""Loaded for every test, in tests/ and in character/tests/ (pyproject.toml): no test reaches the
internet, and none changes the real character/."""

from pathlib import Path

import pytest

CHARACTER = Path(__file__).resolve().parents[1] / "character"


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    """Fail any test that connects anywhere but this machine (so no test can reach fal)."""
    import socket

    real_connect = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise RuntimeError(f"test tried to reach {host}")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded)


@pytest.fixture(autouse=True, scope="session")
def real_character_untouched():
    """Tests that write rules, guides or SKINs use a temporary repo, never the real character/."""

    def snapshot():
        files = (p for p in CHARACTER.rglob("*") if p.is_file() and p.suffix != ".pyc")
        return {
            p: (p.stat().st_size, p.stat().st_mtime_ns) if p.suffix == ".webp" else p.read_bytes()
            for p in files
        }

    before = snapshot()
    yield
    assert snapshot() == before, "a test changed the real character/"
