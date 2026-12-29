import contextlib
import io
from pathlib import Path

import pytest
from PIL import Image

CHARACTERS = Path(__file__).parent / "fixtures" / "characters"
ROBOT = CHARACTERS / "robot"  # has an NFT collection
MASCOT = CHARACTERS / "mascot"  # has none
# The policy of the robot's collection. Made up: no asset of it exists.
FIRST_POLICY = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef01"


def png_bytes(color=(200, 50, 50), size=(64, 48), fmt="PNG") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


@pytest.fixture
def meme_png() -> bytes:
    return png_bytes()


@pytest.fixture
def tmp_character(tmp_path):
    """A writable copy of the robot, for tests that change its files."""
    from fraug.character import load_character

    return copy_character(tmp_path / "character"), load_character


def add_nft(library, data, *, fingerprint, unit, traits, today):
    """An NFT item, as the page and batch add one (through a Subject)."""
    from fraug.sources import Subject

    subject = Subject("nft", data, tuple(traits), fingerprint=fingerprint, unit=unit)
    return library.add_subject(subject, today=today)


@pytest.fixture(autouse=True)
def robot_is_the_character(monkeypatch):
    """These tests are the engine's: here the default character is the robot, whoever lives in
    this repo's character/. Its own tests are in character/tests/."""
    from fraug import character

    monkeypatch.setattr(character, "DEFAULT_DIR", ROBOT)
    character.load_default.cache_clear()
    yield
    character.load_default.cache_clear()


def copy_character(to):
    """A writable copy of the robot, as a repo's character/."""
    import shutil

    return shutil.copytree(ROBOT, to)


@contextlib.contextmanager
def serving(app):
    """The real page over HTTP, on a free port of this machine; yields an httpx client."""
    import threading

    import httpx

    from fraug.surfaces.page import make_server

    httpd = make_server(app, port=0)
    # Our own request loop instead of serve_forever/shutdown: shutdown() waits forever if the
    # loop misses its stop request (seen now and then on macOS), which hung the whole suite.
    httpd.timeout = 0.05
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            httpd.handle_request()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    port = httpd.server_address[1]
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10)
    yield client
    client.close()
    stop.set()
    thread.join(timeout=5)
    httpd.server_close()


@pytest.fixture(scope="session")
def robot():
    from fraug.character import load_character

    return load_character(ROBOT)


@pytest.fixture(scope="session")
def mascot():
    from fraug.character import load_character

    return load_character(MASCOT)
