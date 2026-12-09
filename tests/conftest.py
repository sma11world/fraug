import io

import pytest
from PIL import Image


def png_bytes(color=(200, 50, 50), size=(64, 48), fmt="PNG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.fixture
def meme_png() -> bytes:
    return png_bytes()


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
