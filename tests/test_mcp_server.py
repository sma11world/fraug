import io
import json
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import FIRST_POLICY, png_bytes
from fake_chain import FP_23, FP_26, OTHER_NAME, OTHER_POLICY, FakeChain
from PIL import Image
from test_server import FakeModel

from fraug.character import load_character, load_default
from fraug.engine import Config
from fraug.gallery import Gallery, Pick
from fraug.sources.cardano import Collection
from fraug.surfaces import mcp
from fraug.surfaces.desk import Desk
from fraug.surfaces.mcp import Tools, handle, serve
from fraug.surfaces.studio import Studio

ROBOT = Path(__file__).parent / "fixtures" / "characters" / "robot"


def make_studio(tmp_path, model, character=None):
    ref = tmp_path / "refs" / "fraug.png"
    ref.parent.mkdir(exist_ok=True)
    ref.write_bytes(png_bytes())
    return Studio.build(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=Config("fake/model", 0.04, 3, 20.0, [ref]),
        model=model,
        character=character,
        collection=Collection(
            tmp_path / "skin",
            policy=FIRST_POLICY,
            get_json=FakeChain().get_json,
            get_bytes=FakeChain().get_bytes,
        ),
    )


@pytest.fixture
def tools(tmp_path):
    model = FakeModel()
    t = Tools(make_studio(tmp_path, model))
    assert not call(t, "init")["isError"]
    return t, model


def call(tools, name, **arguments):
    message = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    return handle(tools, message)["result"]


def test_handshake_and_tool_list(tools):
    t, _ = tools
    init = handle(
        t,
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        },
    )
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert "tools" in init["result"]["capabilities"]
    assert handle(t, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    names = {
        x["name"]
        for x in handle(t, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    }
    assert names == {"init", "make_skin", "regen_skin", "fraugify_meme", "spend"}
    assert handle(t, {"jsonrpc": "2.0", "id": 3, "method": "nope"})["error"]["code"] == -32601


def test_make_skin_regen_and_approved_is_free(tools):
    t, model = tools
    made = call(t, "make_skin", asset=FP_23)
    assert not made["isError"] and model.calls == 1
    assert [c["type"] for c in made["content"]] == ["text", "image"]
    again = call(t, "regen_skin", asset=FP_23, note="more tin")
    assert not again["isError"] and model.calls == 2
    item = t.studio.library.list_memes()[0]
    rejects = t.studio.library.meta(item)["rejects"]
    assert rejects == [{"run": 1, "reasons": [], "note": "more tin"}]
    t.studio.library.approve(item, 2, 1, t.studio.library.root.parent / "skins")
    free = call(t, "make_skin", asset=FP_23)
    assert "already has an approved SKIN" in free["content"][0]["text"] and model.calls == 2
    locked = call(t, "regen_skin", asset=FP_23)
    assert locked["isError"] and model.calls == 2


def test_fraugify_uses_the_assets_skin_or_the_plain_fraug(tools, tmp_path):
    t, model = tools
    meme = tmp_path / "meme.png"
    meme.write_bytes(png_bytes())
    plain = call(t, "fraugify_meme", image_path=str(meme), asset=FP_26)
    assert (
        f"the {load_default().plain}" in plain["content"][0]["text"]
        and "no generated SKIN" in plain["content"][0]["text"]
    )
    call(t, "make_skin", asset=FP_23)
    skinned = call(t, "fraugify_meme", image_path=str(meme), asset=FP_23)
    assert "the SKIN of" in skinned["content"][0]["text"]
    assert len([c for c in skinned["content"] if c["type"] == "image"]) == 3
    bad = call(t, "fraugify_meme", image_path=str(tmp_path / "notes.txt"))
    assert bad["isError"]


def test_spend_and_the_stdio_loop(tools):
    t, _ = tools
    assert "left" in call(t, "spend")["content"][0]["text"]
    out = io.StringIO()
    serve(t, io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\nnot json\n'), out)
    lines = [json.loads(x) for x in out.getvalue().splitlines()]
    assert lines[0]["result"] == {} and lines[1]["error"]["code"] == -32700


def test_init_is_required_first_and_explains_the_tool(tools):
    t, model = tools
    fresh = Tools(t.studio)
    blocked = call(fresh, "make_skin", asset=FP_23)
    assert blocked["isError"] and "init" in blocked["content"][0]["text"]
    assert call(fresh, "spend")["isError"] and model.calls == 0
    guide = call(fresh, "init")
    text = guide["content"][0]["text"]
    assert not guide["isError"]
    for words in (
        "fal.ai/dashboard/keys",
        "REVIEW",
        "Approve",
        "open source",
        "abcdef",
        "$0.04",
        load_default().home,
        str(mcp.ROOT),
    ):
        assert words in text, words
    assert "animation" not in text  # the v1 roadmap line is gone
    assert not call(fresh, "spend")["isError"]


def test_init_walks_through_setup_when_it_is_missing(tools):
    t, model = tools
    status = {"ok": False}
    fresh = Tools(
        None,
        status=lambda: (status["ok"], "Ready." if status["ok"] else "No FAL_KEY in .env."),
        make_studio=lambda: t.studio,
    )
    text = call(fresh, "init")["content"][0]["text"]
    assert "No FAL_KEY in .env." in text and "fraug init --cap" in text
    assert "never paste" in text.lower()
    still = call(fresh, "make_skin", asset=FP_23)
    assert still["isError"] and "No FAL_KEY" in still["content"][0]["text"]
    status["ok"] = True
    assert not call(fresh, "make_skin", asset=FP_23)["isError"] and model.calls == 1


def test_any_cardano_nft_or_a_picture_gets_a_skin_that_stays_local(tools, tmp_path):
    t, model = tools
    other = call(t, "make_skin", asset=OTHER_POLICY + OTHER_NAME)
    assert not other["isError"] and model.calls == 1
    picture = tmp_path / "toy.png"
    picture.write_bytes(png_bytes())
    upload = call(t, "make_skin", image_path=str(picture))
    assert not upload["isError"] and model.calls == 2
    assert "toy.png" in upload["content"][0]["text"]
    again = call(t, "regen_skin", image_path=str(picture), note="shinier")
    assert not again["isError"] and model.calls == 3
    items = t.studio.library.list_memes()
    assert len(items) == 2  # the same picture opens the same item, as an NFT does
    desk = Desk(t.studio)
    for item in items:
        desk.approve(item, 1, 1)
    assert not list(tmp_path.rglob("*.webp")) and not list(tmp_path.rglob("approved.json"))
    assert len(list((tmp_path / "collection" / "mine").iterdir())) == 2


def test_a_skin_needs_exactly_one_of_an_nft_or_a_picture(tools, tmp_path):
    t, model = tools
    picture = tmp_path / "toy.png"
    picture.write_bytes(png_bytes())
    for args in ({}, {"asset": FP_23, "image_path": str(picture)}):
        for tool in ("make_skin", "regen_skin"):
            refused = call(t, tool, **args)
            assert refused["isError"] and "not both" in refused["content"][0]["text"]
    missing = call(t, "make_skin", image_path=str(tmp_path / "nope.png"))
    assert missing["isError"] and "existing PNG" in missing["content"][0]["text"]
    assert model.calls == 0


def test_the_robot_speaks_for_itself(tmp_path):
    robot = load_character(ROBOT)
    t = Tools(make_studio(tmp_path, FakeModel(), robot), character=robot)
    hello = handle(t, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    listed = handle(t, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["result"]["tools"]
    text = call(t, "init")["content"][0]["text"]
    words = hello["result"]["instructions"] + json.dumps(listed) + text
    assert robot.name in words and robot.plain in words
    assert "fraug SKIN" not in words


def test_chat_uses_a_rule_saved_while_it_runs(tmp_path, tmp_character):
    root, load = tmp_character
    model = FakeModel()
    t = Tools(make_studio(tmp_path, model, load(root)))
    call(t, "init")
    picture = tmp_path / "toy.png"
    picture.write_bytes(png_bytes())
    call(t, "make_skin", image_path=str(picture))
    rules = root / "rules.toml"
    rules.write_text(rules.read_text().replace("Robot first:", "Robot always first:"))
    call(t, "regen_skin", image_path=str(picture))
    assert "Robot first:" in model.prompts[0] and "Robot always first:" in model.prompts[1]
    rules.write_text("general = 5")
    refused = call(t, "regen_skin", image_path=str(picture))
    assert refused["isError"] and "rules.toml" in refused["content"][0]["text"]
    assert model.calls == 2


# === the shared gallery in chat ===


def share(tools, fingerprint=FP_23, policy=FIRST_POLICY, color="teal"):
    """A SKIN somebody else made and shared. Returns the gallery's picture."""
    root = tools.studio.library.root.parent
    png = root / f"{color}.png"
    Image.new("RGB", (64, 64), color).save(png)
    return Gallery.at(policy[:8], root).publish(fingerprint, png, Pick("elsewhere", 1, 1))


def look_used(tools, model, tmp_path):
    """The colour of the look a meme of FP_23 is made with, and what chat says it was."""
    meme = tmp_path / "meme.png"
    meme.write_bytes(png_bytes())
    said = call(tools, "fraugify_meme", image_path=str(meme), asset=FP_23)
    assert not said["isError"], said
    library = tools.studio.library
    item = next(i for i in library.list_memes() if library.meta(i)["kind"] == "meme")
    saved = library.run_dir(item, library.runs(item)[-1]) / "fraug.png"
    if saved.exists():
        with Image.open(saved) as image:
            assert image.format == "PNG"
    return saved, said["content"][0]["text"]


def test_make_skin_returns_the_shared_skin_free(tools):
    t, model = tools
    shared = share(t)
    free = call(t, "make_skin", asset=FP_23, note="more tin")
    text = free["content"][0]["text"]
    assert model.calls == 0 and "shared gallery" in text and str(shared) in text
    assert "regen_skin" in text and free["content"][1]["type"] == "image"
    assert not call(t, "regen_skin", asset=FP_23)["isError"] and model.calls == 1
    call(t, "make_skin", asset=FP_26)  # nobody shared this one
    assert model.calls == 2


def test_a_meme_takes_your_approved_skin_then_the_shared_one_then_your_newest(tools, tmp_path):
    t, model = tools
    library = t.studio.library
    saved, said = look_used(t, model, tmp_path)
    assert not saved.exists() and "no generated SKIN" in said
    call(t, "make_skin", asset=FP_23)
    item = next(i for i in library.list_memes() if library.meta(i)["kind"] == "skin")
    mine = (library.run_dir(item, 1) / "try-1.png").read_bytes()
    saved, said = look_used(t, model, tmp_path)
    assert saved.read_bytes() == mine and "with the SKIN of" in said
    share(t)
    before = model.calls
    saved, said = look_used(t, model, tmp_path)
    assert saved.read_bytes() != mine and "with the shared SKIN of" in said
    assert model.calls == before + 1
    library.approve(item, 1, 1, tmp_path / "skins")
    saved, said = look_used(t, model, tmp_path)
    assert saved.read_bytes() == mine and "with the SKIN of" in said


def test_a_shared_skin_comes_from_the_nfts_own_collection(tools):
    t, model = tools
    share(t, policy="cdcdcdcd" * 7)
    call(t, "make_skin", asset=FP_23)
    assert model.calls == 1


def test_the_chat_tools_describe_the_character_from_its_files():
    robot = replace(load_default(), note_example="shinier")
    said = mcp.instructions(robot)
    note = mcp.note_schema(robot)["description"]
    assert robot.description in said and "'shinier'" in said
    assert note == "Optional direction, e.g. 'shinier'"
