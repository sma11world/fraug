"""/teach over HTTP, with the robot character."""

import json
import re
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import serving
from fake_chain import NAME_23, FakeChain
from test_mcp_server import call
from test_teach import Model, Shop, toml

from fraug.character import load_character
from fraug.gallery import Gallery
from fraug.sources.cardano import Collection, fingerprint
from fraug.surfaces.mcp import Tools
from fraug.surfaces.page import App
from fraug.surfaces.studio import Studio
from fraug.teach import Teach, guide

HEADERS = {"X-Fraug": "1"}


@pytest.fixture
def page(tmp_path, tmp_character):
    shop = Shop(tmp_path, tmp_character)
    for _ in range(5):
        shop.reject(shop.skin("Claw"), ["rust"])
    for _ in range(5):
        shop.approve(shop.skin("Wheels"))
    with serving(App(studio=shop.studio)) as client:
        yield client, shop


def card(client, trait="Claw"):
    return next(t for t in client.get("/api/teach").json()["traits"] if t["trait"] == trait)


def post(client, action, **data):
    return client.post(f"/api/teach/{action}", json=data, headers=HEADERS)


def test_from_a_failing_trait_to_a_saved_rule(page):
    client, shop = page
    state = client.get("/api/teach").json()
    first = state["traits"][0]
    assert state["rate"] == 0.5 and state["collection"] == "abcdef01"
    assert first["trait"] == "Claw" and first["needs_rule"]
    assert (first["failed"], first["judged"], first["reasons"]) == (5, 5, [["rust", 5]])
    assert client.get(first["rejected"][0]["thumb"]).headers["content-type"] == "image/jpeg"
    before = toml(shop)
    shown = post(client, "preview", trait="Claw", text="One big claw.").json()["prompt"]
    assert "One big claw." in shown and toml(shop) == before
    saved = post(client, "rule", trait="Claw", text="One big claw.", expected="").json()
    assert (saved["rule"], saved["judged"], saved["needs_rule"]) == ("One big claw.", 0, False)
    assert card(client) == saved and 'Claw = "One big claw."' in toml(shop)


def test_a_stale_save_is_a_409_and_bad_requests_are_400(page):
    client, shop = page
    post(client, "rule", trait="Claw", text="First.", expected="")
    late = post(client, "rule", trait="Claw", text="Second.", expected="")
    assert late.status_code == 409 and "Reload" in late.json()["error"]
    assert "Second" not in toml(shop)
    assert post(client, "rule", trait="Claw", text="No expected.").status_code == 400
    assert post(client, "rule", trait="Clwa", text="x", expected="").status_code == 400
    assert post(client, "nope", trait="Claw").status_code == 404


def test_other_websites_cannot_teach(page):
    client, shop = page
    before = toml(shop)
    for action in ("preview", "rule", "ref", "try"):
        data = {"trait": "Claw", "text": "x", "expected": "", "fingerprint": None}
        assert client.post(f"/api/teach/{action}", json=data).status_code == 403
    assert toml(shop) == before


def test_starring_a_reference_on_the_page(page):
    client, shop = page
    [newest, *_] = card(client, "Wheels")["approved"]
    starred = post(client, "ref", trait="Wheels", fingerprint=newest["fingerprint"]).json()
    assert [r["fingerprint"] for r in starred["refs"]] == [newest["fingerprint"]]
    assert starred["by"] == "owner"
    rejected = post(client, "ref", trait="Claw", fingerprint="asset1fake0001")
    assert rejected.status_code == 400
    assert post(client, "ref", trait="Wheels", fingerprint=None).json()["refs"] == []


def test_references_show_without_the_owners_library(page, tmp_path):
    client, shop = page
    gallery = shop.root / "collections" / "abcdef01" / "gallery"
    gallery.mkdir()
    (gallery / "asset1shared.webp").write_bytes(b"webp")
    entry = {"good": "One claw.", "refs": ["asset1shared", "asset1gone"], "by": "owner"}
    guide.save(guide.guide_file(shop.root, "abcdef01"), {"Claw": entry})
    shared, gone = card(client)["refs"]
    assert client.get(shared["thumb"]).content == b"webp" and gone["thumb"] is None
    for bad in ("abcdef01/asset1gone", "asset1shared", "..%2Fconfig", "abcdef01/..%2F..%2Fx"):
        assert client.get(f"/gallery/{bad}.webp").status_code == 404


def test_the_old_trait_page_is_gone(page):
    client, _ = page
    assert client.get("/teach").status_code == 200
    assert 'href="/teach"' in client.get("/").text
    assert client.get("/traits").status_code == client.get("/api/traits").status_code == 404


def test_the_page_says_nothing_about_fraug_for_another_character(page):
    client, _ = page
    seen = client.get("/teach").text + json.dumps(client.get("/api/teach").json())
    visible = re.sub(r"X-Fraug", "", seen)
    assert "fraug" not in visible.lower()


def test_typed_text_is_never_put_in_as_html():
    html = Path(__file__).parents[1] / "src/fraug/surfaces/static/teach.html"
    for risky in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert risky not in html.read_text()


# === Try it (paid) ===


def settle(client):
    for _ in range(200):
        state = client.get("/api/teach").json()
        if not state["redoing"]:
            return state
        time.sleep(0.02)
    raise AssertionError("still redoing")


def spent(shop):
    ledger = shop.studio.engine.ledger
    return round(sum(json.loads(x)["cost_usd"] for x in ledger.read_text().splitlines()), 4)


def test_try_it_costs_what_the_button_says_and_takes_the_oldest(page):
    client, shop = page
    assert card(client)["try"]["skins"] == 0  # no rule: nothing to try
    assert post(client, "try", trait="Claw", most=5).status_code == 400
    waiting = [shop.skin("Claw", "Wheels") for _ in range(2)]
    shop.skin("Claw", policy="cd" * 28)  # another collection's
    approved = shop.approve(shop.skin("Claw"))
    saved = post(client, "rule", trait="Claw", text="One big claw.", expected="").json()
    before, prompts = spent(shop), len(shop.model.prompts)
    assert saved["try"] == {"skins": 5, "cost_usd": 0.2}
    assert post(client, "try", trait="Claw", most=5).json() == {"started": 5}
    settle(client)
    assert round(spent(shop) - before, 4) == 0.2
    assert all("One big claw." in p for p in shop.model.prompts[prompts:])
    first_five = [
        i for i in shop.library.list_memes() if i.endswith(tuple(f"000{n}" for n in range(1, 6)))
    ]
    assert all(len(shop.library.runs(i)) == 2 for i in first_five)
    assert len(shop.library.runs(approved)) == 1
    again = card(client)
    assert again["try"] == {"skins": 2, "cost_usd": 0.08} and again["waiting"] == 5
    post(client, "try", trait="Claw", most=1)  # never more than the button said
    settle(client)
    assert [len(shop.library.runs(i)) for i in waiting] == [2, 1]


def test_replacing_a_skin_nobody_judged_is_not_a_failure(page):
    client, shop = page
    item = shop.skin("Claw", "Blue Wall")
    post(client, "rule", trait="Claw", text="One big claw.", expected="")
    post(client, "try", trait="Claw", most=5)
    settle(client)
    post(client, "try", trait="Claw", most=1)
    settle(client)
    assert len(shop.library.runs(item)) == 2
    wall = shop.record("Blue Wall")
    assert (wall.judged, wall.waiting) == (0, 1)
    shop.approve(item)
    wall = shop.record("Blue Wall")
    assert (wall.judged, wall.failed) == (1, 0)


def test_a_second_click_cannot_double_up(page):
    client, shop = page
    post(client, "rule", trait="Claw", text="One big claw.", expected="")
    gate, real = threading.Event(), shop.studio.engine.model

    def slow(*args, **kwargs):
        gate.wait(5)
        return real(*args, **kwargs)

    shop.studio.engine.model = slow
    assert post(client, "try", trait="Claw", most=5).json() == {"started": 5}
    assert card(client)["try"]["skins"] == 0
    assert post(client, "try", trait="Claw", most=5).status_code == 400
    gate.set()
    settle(client)
    assert sum(len(shop.library.runs(i)) for i in shop.library.list_memes()) == 15


def test_at_the_cap_it_stops_and_says_so(page):
    client, shop = page
    post(client, "rule", trait="Claw", text="One big claw.", expected="")
    aside = min(shop.library.list_memes())
    shop.library.set_aside(aside, True)
    cap = spent(shop) + 0.08  # room for two
    shop.studio.engine.config = replace(shop.studio.config, monthly_cap_usd=cap)
    assert post(client, "try", trait="Claw", most=5).json() == {"started": 5}
    state = settle(client)
    assert "left this month" in state["problem"] and spent(shop) == round(cap, 4)
    assert post(client, "try", trait="Claw", most=3).status_code == 200
    settle(client)
    assert spent(shop) == round(cap, 4)


def test_a_set_aside_skin_returns_only_once_its_new_try_exists(page):
    client, shop = page
    post(client, "rule", trait="Claw", text="One big claw.", expected="")
    aside = min(shop.library.list_memes())
    shop.library.set_aside(aside, True)
    shop.model.fail = RuntimeError("content policy")
    post(client, "try", trait="Claw", most=1)
    assert "content policy" in settle(client)["problem"]
    assert shop.library.meta(aside)["aside"] and len(shop.library.runs(aside)) == 1
    shop.model.fail = None
    post(client, "try", trait="Claw", most=1)
    assert settle(client)["problem"] == ""
    assert "aside" not in shop.library.meta(aside) and len(shop.library.runs(aside)) == 2


# === the whole loop ===


def test_the_whole_loop_on_a_second_collection_by_page_and_chat(tmp_path, tmp_character):
    """Reject -> needs a rule -> Claude proposes -> a person saves -> the next picture has it,
    in a page and a chat tool that were both already running."""
    policy = "12" * 28
    figure = fingerprint(policy, NAME_23)
    shop = Shop(tmp_path, tmp_character)
    shop.second(policy=policy)
    first_rules = toml(shop)
    chain = FakeChain(policy)
    collection = Collection(
        tmp_path / "cache",
        policy=policy,
        get_json=chain.get_json,
        get_bytes=chain.get_bytes,
    )
    shop.studio.collection = collection
    chat_model = Model()
    chat = Tools(
        Studio.build(
            library_root=shop.library.root,
            ledger=shop.studio.engine.ledger,
            config=shop.studio.config,
            model=chat_model,
            character=load_character(shop.root),
            collection=collection,
        )
    )
    call(chat, "init")
    call(chat, "make_skin", asset=figure)  # its traits include Open Eyes
    nft = shop.library.list_memes()[0]
    bad = [shop.skin("Open Eyes", policy=policy) for _ in range(5)]
    good = [shop.skin("Wheels", policy=policy) for _ in range(5)]

    with serving(App(studio=shop.studio)) as client:
        review = {"approve": good, "redo": bad, "reasons": {i: ["rust"] for i in bad}}
        client.post("/api/review/bulk", json=review, headers=HEADERS)
        state = settle(client)
        assert state["collection"] == policy[:8]
        assert [t["trait"] for t in state["traits"] if t["needs_rule"]] == ["Open Eyes"]

        Teach(chat.studio).propose("Open Eyes", "Both eyes wide open.", "5 of 5 were shut")
        found = card(client, "Open Eyes")
        assert found["proposal"]["why"] == "5 of 5 were shut" and found["rule"] == ""
        text = found["proposal"]["text"]
        saved = post(client, "rule", trait="Open Eyes", text=text, expected="").json()
        assert (saved["judged"], saved["proposal"]) == (0, None)

        client.post(f"/api/memes/{nft}/runs", json={}, headers=HEADERS)
        assert text in shop.model.prompts[-1]
        assert not call(chat, "regen_skin", asset=figure)["isError"]
        assert text not in chat_model.prompts[0] and text in chat_model.prompts[-1]
        assert card(client, "Open Eyes")["judged"] == 1  # the page's try, redone in chat
    assert toml(shop) == first_rules  # the other collection's rules are untouched


def test_another_character_publishes_its_own_gallery_from_nothing(tmp_path, tmp_character):
    shop = Shop(tmp_path, tmp_character)
    item = shop.skin("Claw")
    with serving(App(studio=shop.studio)) as client:
        assert client.get("/api/gallery").json() == {"count": 0, "items": []}
        approved = client.post(
            f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS
        )
        assert approved.status_code == 200, approved.text
        assert client.get("/api/gallery").json()["count"] == 1
    gallery = Gallery.at("abcdef01", tmp_path)
    [fingerprint] = gallery.skins()
    assert gallery.pick(fingerprint).item == item
