import io
import json

import pytest
from conftest import png_bytes
from test_nft import FP_23, FP_26, FakeChain
from test_server import FakeModel

from fraug.generate import Config
from fraug.mcp_server import Tools, handle, serve
from fraug.nft import Collection
from fraug.server import App


@pytest.fixture
def tools(tmp_path):
    ref = tmp_path / "refs" / "fraug.png"
    ref.parent.mkdir()
    ref.write_bytes(png_bytes())
    model = FakeModel()
    app = App(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=Config("fake/model", 0.04, 3, 20.0, [ref]),
        call_model=model,
        collection=Collection(
            tmp_path / "skin", get_json=FakeChain().get_json, get_bytes=FakeChain().get_bytes
        ),
    )
    t = Tools(app)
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
    again = call(t, "regen_skin", asset=FP_23, note="more frog")
    assert not again["isError"] and model.calls == 2
    item = t.app.library.list_memes()[0]
    t.app.approve(item, 2, 1)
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
        "plain green fraug" in plain["content"][0]["text"]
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
    fresh = Tools(t.app)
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
        "e97a1f",
        "animation",
        "$0.04",
    ):
        assert words in text, words
    assert not call(fresh, "spend")["isError"]


def test_init_walks_through_setup_when_it_is_missing(tools):
    t, model = tools
    status = {"ok": False}
    fresh = Tools(
        None,
        status=lambda: (status["ok"], "Ready." if status["ok"] else "No FAL_KEY in .env."),
        make_app=lambda: t.app,
    )
    text = call(fresh, "init")["content"][0]["text"]
    assert "No FAL_KEY in .env." in text and "make init CAP=" in text
    assert "never paste" in text.lower()
    still = call(fresh, "make_skin", asset=FP_23)
    assert still["isError"] and "No FAL_KEY" in still["content"][0]["text"]
    status["ok"] = True
    assert not call(fresh, "make_skin", asset=FP_23)["isError"] and model.calls == 1


def test_only_the_one_collection_for_now(tools):
    t, model = tools
    other = "ab" * 28 + "68696a6b6c"
    refused = call(t, "make_skin", asset=other)
    assert refused["isError"] and "one collection" in refused["content"][0]["text"]
    assert model.calls == 0
