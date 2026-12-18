"""A character without an NFT collection, on every surface (spec/SPEC-fork-kit.md): pictures and
memes work, and what needs a collection says what to do instead."""

import re
import shutil
import sys
from dataclasses import replace

import pytest
from conftest import MASCOT, png_bytes, serving
from fake_chain import FP_23, OTHER_NAME, OTHER_POLICY, FakeChain
from test_mcp_server import call
from test_server import HEADERS, FakeModel

from fraug.engine import Config
from fraug.gallery.__main__ import main as gallery
from fraug.skill import build
from fraug.sources import registry
from fraug.sources.cardano import Collection
from fraug.surfaces import batch, mcp
from fraug.surfaces.mcp import Tools
from fraug.surfaces.page import App
from fraug.surfaces.studio import Studio
from fraug.teach.__main__ import main as teach

UNIT = OTHER_POLICY + OTHER_NAME


@pytest.fixture
def root(tmp_path):
    shutil.copytree(MASCOT, tmp_path / "character")
    yield tmp_path
    registry.registered_policies.cache_clear()


@pytest.fixture
def made(tmp_path, mascot):
    chain, model = FakeChain(), FakeModel()
    studio = Studio.build(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=Config("fake/model", 0.04, 3, 20.0, list(mascot.references)),
        model=model,
        character=mascot,
        collection=Collection(
            tmp_path / "cache", policy="", get_json=chain.get_json, get_bytes=chain.get_bytes
        ),
    )
    return studio, model


def test_the_page_makes_and_keeps_every_kind_of_picture(made, tmp_path):
    studio, model = made
    with serving(App(studio=studio)) as client:
        assert client.get("/api/state").json()["character"]["collections"] == 0

        def post(path, **kwargs):
            return client.post(path, headers={**HEADERS, "X-Filename": "toy.png"}, **kwargs)

        nft = post("/api/nfts", json={"id": UNIT}).json()["id"]
        toy = post("/api/skins", content=png_bytes()).json()["id"]
        meme = post("/api/memes", content=png_bytes()).json()["id"]
        for item in (nft, toy, meme):
            assert post(f"/api/memes/{item}/runs", json={}).status_code == 200
        assert "Owl first" in model.prompts[0] and "Hat: Beanie" in model.prompts[0]
        assert "a round blue owl" in model.prompts[2]
        for item in (nft, toy):
            done = post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1})
            assert done.status_code == 200, done.text
        assert len(list((tmp_path / "collection" / "mine").iterdir())) == 2
        assert not list(tmp_path.rglob("*.webp"))
        assert client.get("/api/gallery").json()["count"] == 2  # yours, marked local
        review = client.get("/api/review?status=approved&offset=0&limit=9").json()
        assert review["counts"]["total"] is None

        for body in ({"id": FP_23}, {"random": True}):
            refused = post("/api/nfts", json=body)
            assert refused.status_code == 400
            assert "fraug add-collection" in refused.json()["error"]
        teaching = client.get("/api/teach")
        assert teaching.status_code == 400 and "no NFT collection" in teaching.json()["error"]


def test_the_page_hides_what_needs_a_collection():
    html = (registry.ROOT / "src/fraug/surfaces/static/index.html").read_text()
    assert 'id="random" data-needs="collection"' in html
    assert 'href="/teach" data-needs="collection"' in html


def test_chat_makes_every_kind_of_picture(made, tmp_path):
    studio, model = made
    tools = Tools(studio)
    guide = call(tools, "init")["content"][0]["text"]
    assert "no NFT collection" in guide and "Cardano policy" not in guide
    assert "fingerprint" not in guide + str(mcp.tool_list(studio.character))
    picture = tmp_path / "toy.png"
    picture.write_bytes(png_bytes())
    assert not call(tools, "make_skin", asset=UNIT)["isError"]
    assert not call(tools, "make_skin", image_path=str(picture))["isError"]
    said = call(tools, "fraugify_meme", image_path=str(picture), asset=UNIT)
    assert "with the SKIN of" in said["content"][0]["text"] and model.calls == 3
    refused = call(tools, "make_skin", asset=FP_23)
    assert refused["isError"] and "full unit hex" in refused["content"][0]["text"]
    assert model.calls == 3


def test_chat_starts_before_setup(root):
    assert mcp.active_policy(root) == ""


def test_the_commands_that_need_a_collection_say_so(root, monkeypatch, capsys):
    assert gallery(["fingerprints"], root=root) == 1
    assert teach(["list"], root=root) == teach(["report"], root=root) == 1
    monkeypatch.setattr(batch, "ROOT", root)
    monkeypatch.setattr(batch.Engine, "load", lambda root: pytest.fail("went on"))
    monkeypatch.setattr(sys, "argv", ["fraug batch", "5"])
    with pytest.raises(SystemExit) as stopped:
        batch.main()
    out, err = capsys.readouterr()
    for said in (out, *err.strip().splitlines(), str(stopped.value)):
        assert "no NFT collection yet. Add one with `fraug add-collection`" in said, said


def test_there_is_nothing_to_check_in_the_gallery(root, capsys):
    assert gallery(["check"], root=root) == 0 and "gallery OK" in capsys.readouterr().out


def test_an_owl_is_an_owl_and_a_fox_has_foxes_everywhere(mascot):
    """The mascot's own name starts with a vowel too: "an ollie"."""
    fox = replace(mascot, name="fox", article="a", plural="foxes", plain="original fox")
    for character, wrong in ((mascot, r"\b[Aa] ollie|original an"), (fox, r"foxs|\ban fox")):
        said = [mcp.instructions(character), str(mcp.tool_list(character))]
        said += [mcp.guide(character, 0.04, 3)]
        said += [data.decode() for name, data in build(character).items() if name.endswith(".md")]
        text = "\n".join(said)
        assert not re.search(wrong, text), re.search(wrong, text)
        assert character.one in text and character.plural in text


def test_the_page_is_named_after_the_character():
    html = (registry.ROOT / "src/fraug/surfaces/static/index.html").read_text()
    heading = '<span data-word="name"></span> input <span data-word="name"></span> output'
    assert f"<h1>{heading}</h1>" in html
    assert "document.title = `${c.name} input ${c.name} output`" in html
    assert "fraug input fraug output" not in html
