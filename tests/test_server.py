import json
import threading
from datetime import datetime

import httpx
import pytest
from conftest import png_bytes
from test_nft import FP_23, FP_26, NAME_23, NAME_26, FakeChain

from fraug.budget import record
from fraug.generate import Config, ModelResult
from fraug.nft import POLICY_ID, Collection
from fraug.server import App, make_server

HEADERS = {"X-Fraug": "1"}


class FakeModel:
    def __init__(self):
        self.calls = 0
        self.shapes = []
        self.prompts = []
        self.fail_with = None

    def __call__(self, images, prompt, num_images, shape="auto"):
        self.calls += 1
        self.shapes.append(shape)
        self.prompts.append(prompt)
        if self.fail_with:
            raise self.fail_with
        return ModelResult(images=[png_bytes(color=(0, i * 80, 0)) for i in range(num_images)])


@pytest.fixture
def server(tmp_path):
    ref = tmp_path / "refs" / "fraug.png"
    ref.parent.mkdir()
    ref.write_bytes(png_bytes())
    config = Config("fake/model", 0.07, 3, 20.0, [ref])
    model = FakeModel()
    app = App(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=config,
        call_model=model,
        collection=Collection(
            tmp_path / "skin", get_json=FakeChain().get_json, get_bytes=FakeChain().get_bytes
        ),
    )
    httpd = make_server(app, port=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    port = httpd.server_address[1]
    client = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10)
    yield client, app, model
    client.close()
    httpd.shutdown()
    httpd.server_close()


def upload(client, data=None, name="cat meme.png"):
    return client.post(
        "/api/memes",
        content=data if data is not None else png_bytes(),
        headers={**HEADERS, "X-Filename": name},
    )


def fraugify(client, meme_id, note=""):
    return client.post(f"/api/memes/{meme_id}/runs", json={"note": note}, headers=HEADERS)


def test_page_is_served(server):
    client, _, _ = server
    response = client.get("/")
    assert response.status_code == 200
    assert "Fraugify" in response.text


def test_upload_then_fraugify_gives_three_tries_on_disk_and_in_the_response(server):
    client, app, model = server
    meme_id = upload(client).json()["id"]
    response = fraugify(client, meme_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["run"] == 1
    assert len(body["tries"]) == 3
    for url in body["tries"]:
        image = client.get(url)
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
    assert len(list(app.library.run_dir(meme_id, 1).glob("try-*.png"))) == 3
    assert model.calls == 1


def test_non_image_upload_is_rejected_in_plain_words(server):
    client, _, _ = server
    response = upload(client, data=b"hello", name="notes.txt")
    assert response.status_code == 400
    assert "PNG, JPEG or WebP" in response.json()["error"]


def test_post_without_the_page_header_is_refused(server):
    """Stops other websites from spending money through this server (no CORS preflight passes)."""
    client, _, model = server
    meme_id = upload(client).json()["id"]
    response = client.post(f"/api/memes/{meme_id}/runs", content='{"note": ""}')
    assert response.status_code == 403
    assert model.calls == 0


def test_requests_for_another_host_name_are_refused(server):
    """Stops DNS-rebinding pages from reaching the server under their own host name."""
    client, _, _ = server
    response = client.get("/api/state", headers={"Host": "evil.example:8765"})
    assert response.status_code == 403


def test_pick_saves_the_try_full_size_and_returns_a_download_url(server):
    client, app, _ = server
    meme_id = upload(client).json()["id"]
    fraugify(client, meme_id)
    response = client.post(f"/api/memes/{meme_id}/pick", json={"run": 1, "try": 2}, headers=HEADERS)
    assert response.status_code == 200, response.text
    picked = app.library.meme_dir(meme_id) / "picked" / f"{meme_id}-001-2.png"
    assert picked.read_bytes() == (app.library.run_dir(meme_id, 1) / "try-2.png").read_bytes()
    assert client.get(response.json()["url"]).content == picked.read_bytes()


def test_pick_of_a_try_that_does_not_exist_is_a_404(server):
    client, _, _ = server
    meme_id = upload(client).json()["id"]
    response = client.post(f"/api/memes/{meme_id}/pick", json={"run": 1, "try": 9}, headers=HEADERS)
    assert response.status_code == 404


def test_run_again_uses_the_stored_meme_and_saves_the_note(server):
    client, app, _ = server
    meme_id = upload(client).json()["id"]
    fraugify(client, meme_id)
    body = fraugify(client, meme_id, note="make it tiny").json()
    assert body["run"] == 2
    assert (app.library.run_dir(meme_id, 2) / "note.txt").read_text() == "make it tiny"


def test_state_shows_spend_and_history_newest_first(server):
    client, app, _ = server
    first = upload(client, name="first.png").json()["id"]
    fraugify(client, first)
    second = upload(client, name="second.png").json()["id"]
    state = client.get("/api/state").json()
    assert state["spend"]["spent_usd"] == pytest.approx(0.21)
    assert state["spend"]["cap_usd"] == 20.0
    assert state["run_cost_usd"] == pytest.approx(0.21)
    assert [m["id"] for m in state["memes"]] == [second, first]
    assert len(state["memes"][1]["runs"][0]["tries"]) == 3


def test_spend_survives_a_restart(server, tmp_path):
    client, app, _ = server
    record(app.ledger, now=datetime.now(), model="m", images=3, cost_usd=1.5)
    restarted = App(
        library_root=app.library.root, ledger=app.ledger, config=app.config, call_model=None
    )
    assert restarted.state()["spend"]["spent_usd"] == pytest.approx(1.5)


def test_run_past_the_cap_says_whats_left_and_makes_no_call(server):
    client, app, model = server
    record(app.ledger, now=datetime.now(), model="m", images=1, cost_usd=19.9)
    meme_id = upload(client).json()["id"]
    response = fraugify(client, meme_id)
    assert response.status_code == 402
    assert "left this month" in response.json()["error"]
    assert model.calls == 0


def test_failing_model_shows_its_message_and_leaves_no_run(server):
    client, app, model = server
    model.fail_with = RuntimeError("content policy refused this image")
    meme_id = upload(client).json()["id"]
    response = fraugify(client, meme_id)
    assert response.status_code == 502
    assert "content policy" in response.json()["error"]
    assert client.get("/api/state").json()["memes"][0]["runs"] == []
    assert not app.ledger.exists()


def test_files_outside_the_library_are_not_served(server):
    client, _, _ = server
    for path in ("/files/../config.json", "/files/%2e%2e/%2e%2e/etc/passwd", "/files/nope.png"):
        assert client.get(path).status_code == 404


def test_unknown_meme_is_a_404(server):
    client, _, _ = server
    assert fraugify(client, "2026-01-01-nope").status_code == 404


def add_nft(client, **body):
    return client.post("/api/nfts", json=body, headers=HEADERS)


def test_nft_by_any_id_form_opens_one_item_named_by_fingerprint(server):
    client, app, _ = server
    ids = [add_nft(client, id=x).json()["id"] for x in (FP_23, POLICY_ID + NAME_23, NAME_23)]
    assert len(set(ids)) == 1
    assert ids[0].endswith(FP_23)
    item = client.get("/api/state").json()["memes"][0]
    assert item["kind"] == "skin"
    assert item["fingerprint"] == FP_23
    assert item["unit"] == POLICY_ID + NAME_23


def test_nft_state_shows_no_readable_name_or_traits(server):
    client, _, _ = server
    add_nft(client, id=FP_23)
    text = client.get("/api/state").text
    assert "Figure" not in text
    assert "Rat" not in text


def test_bad_nft_id_is_a_400_and_costs_nothing(server):
    client, app, model = server
    response = add_nft(client, id="Name #02690")
    assert response.status_code == 400
    assert "asset" in response.json()["error"]
    assert model.calls == 0
    assert not app.ledger.exists()


def test_random_nft_and_fraugify_gives_square_runs(server):
    client, _, model = server
    item_id = add_nft(client, random=True).json()["id"]
    assert fraugify(client, item_id).status_code == 200
    assert model.shapes == ["square"]


def choose(client, **body):
    return client.post("/api/fraug", json=body, headers=HEADERS)


def test_choose_a_try_as_the_fraug_and_memes_use_it(server):
    client, app, model = server
    meme_id = upload(client).json()["id"]
    first = fraugify(client, meme_id).json()["tries"][1]
    assert client.get("/api/state").json()["fraug"] is None
    response = choose(client, url=first)
    assert response.status_code == 200, response.text
    assert client.get("/api/state").json()["fraug"]["url"] == first
    fraugify(client, meme_id)
    used = client.get("/api/state").json()["memes"][0]["runs"][0]["fraug"]
    assert client.get(used).content == client.get(first).content


def test_chosen_fraug_survives_a_restart_and_can_be_reset(server):
    client, app, _ = server
    meme_id = upload(client).json()["id"]
    url = fraugify(client, meme_id).json()["tries"][0]
    choose(client, url=url)
    restarted = App(library_root=app.library.root, ledger=app.ledger, config=app.config)
    assert restarted.state()["fraug"]["url"] == url
    choose(client, reset=True)
    assert client.get("/api/state").json()["fraug"] is None


def test_choosing_something_that_is_not_a_saved_try_is_refused(server):
    client, _, _ = server
    for url in ("/files/../config.json", "/files/nope/runs/001/try-1.png", "https://x/y.png"):
        assert choose(client, url=url).status_code == 404


def test_review_lists_generated_skins_and_approve_moves_them(server):
    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    review = client.get("/api/review?status=pending").json()
    assert review["counts"]["generated"] == 0 and review["items"] == []
    fraugify(client, item)
    review = client.get("/api/review?status=pending").json()
    assert [i["id"] for i in review["items"]] == [item]
    assert len(review["items"][0]["runs"][0]["thumbs"]) == 1
    assert review["counts"] == {"approved": 0, "aside": 0, "generated": 1, "total": 2}
    response = client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert client.get("/api/review?status=pending").json()["items"] == []
    approved = client.get("/api/review?status=approved").json()
    assert approved["counts"]["approved"] == 1
    assert approved["items"][0]["approved"] == {"run": 1, "try": 1}
    assert (app.collection_out / f"{FP_23}.png").is_file()
    assert (app.gallery_out / f"{FP_23}.webp").is_file()  # the web copy that goes in git


def test_approving_keeps_picks_made_on_other_machines(server):
    client, app, _ = server
    app.picks_file.parent.mkdir(parents=True, exist_ok=True)
    theirs = {"item": "2026-01-01-elsewhere", "run": 1, "try": 1}
    app.picks_file.write_text(json.dumps({FP_26: theirs}))
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert json.loads(app.picks_file.read_text()) == {
        FP_23: {"item": item, "run": 1, "try": 1},
        FP_26: theirs,
    }


def test_thumbnails_are_small_jpegs_of_library_images(server):
    client, _, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    url = fraugify(client, item).json()["tries"][0]
    thumb = client.get(url.replace("/files/", "/thumbs/", 1))
    assert thumb.status_code == 200 and thumb.headers["content-type"] == "image/jpeg"
    assert client.get("/thumbs/../config.json").status_code == 404


def test_review_shows_the_note_each_run_used(server):
    client, _, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    fraugify(client, item, note="more frog")
    runs = client.get("/api/review?status=pending").json()["items"][0]["runs"]
    assert [(r["run"], r["note"]) for r in runs] == [(2, "more frog"), (1, "")]


def test_refine_edits_that_exact_try_with_the_note(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    seen = []
    original = model.__call__

    def spy(images, prompt, n, shape="auto"):
        seen.append((images, prompt, shape))
        return original(images, prompt, n, shape)

    model.__class__ = type(
        "SpyModel", (type(model),), {"__call__": lambda self, *a, **k: spy(*a, **k)}
    )
    response = client.post(
        f"/api/memes/{item}/runs",
        json={"note": "no pink tummy", "refine": {"run": 1, "try": 1}},
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    images, prompt, shape = seen[-1]
    assert images == [app.library.run_dir(item, 1) / "try-1.png"]
    assert prompt.endswith("no pink tummy") and "Keep everything" in prompt and shape == "square"
    runs = client.get("/api/review?status=pending").json()["items"][0]["runs"]
    assert runs[0]["note"] == "[refine run 1 try 1] no pink tummy"


def test_refine_without_a_note_is_refused_and_costs_nothing(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    calls = model.calls
    response = client.post(
        f"/api/memes/{item}/runs",
        json={"note": " ", "refine": {"run": 1, "try": 1}},
        headers=HEADERS,
    )
    assert response.status_code == 400 and model.calls == calls


def test_restart_makes_a_fresh_run_and_archives_the_old_ones(server):
    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    fraugify(client, item, note="more frog")
    response = client.post(f"/api/memes/{item}/restart", json={}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert app.library.runs(item) == [3]
    assert (app.library.run_dir(item, 3) / "note.txt").read_text() == ""
    archives = list((app.library.meme_dir(item) / "runs-archive").iterdir())
    assert len(archives) == 1 and sorted(p.name for p in archives[0].iterdir()) == ["001", "002"]
    assert [i["id"] for i in client.get("/api/review?status=pending").json()["items"]] == [item]


def test_restart_that_fails_keeps_every_run(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    model.fail_with = RuntimeError("fal is down")
    assert client.post(f"/api/memes/{item}/restart", json={}, headers=HEADERS).status_code == 502
    assert app.library.runs(item) == [1]


def test_approved_skins_are_locked_against_every_change(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    assert (
        client.post(
            f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS
        ).status_code
        == 200
    )
    before = sorted(str(p) for p in app.library.meme_dir(item).rglob("*"))
    calls = model.calls
    attempts = [
        ("runs", {"note": ""}),
        ("runs", {"note": "x", "refine": {"run": 1, "try": 1}}),
        ("restart", {}),
        ("approve", {"run": 2, "try": 1}),
    ]
    for action, body in attempts:
        response = client.post(f"/api/memes/{item}/{action}", json=body, headers=HEADERS)
        assert response.status_code == 409, (action, response.text)
        assert "locked" in response.json()["error"]
    assert model.calls == calls
    assert sorted(str(p) for p in app.library.meme_dir(item).rglob("*")) == before
    assert app.library.meta(item)["approved"] == {"run": 1, "try": 1}
    # approving the same pick again is harmless
    assert (
        client.post(
            f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS
        ).status_code
        == 200
    )


def test_every_approval_is_written_to_the_tracked_picks_file(server):
    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    picks = json.loads(app.picks_file.read_text())
    assert picks[FP_23] == {"item": item, "run": 1, "try": 1}


def test_bulk_review_approves_the_rest_and_redoes_rejects_in_the_background(server):
    import time

    client, app, model = server
    a = add_nft(client, id=FP_23).json()["id"]
    b = add_nft(client, id=FP_26).json()["id"]
    fraugify(client, a)
    fraugify(client, b)
    response = client.post("/api/review/bulk", json={"approve": [a], "redo": [b]}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert response.json() == {"approved": 1, "queued": 1, "aside": 0}
    assert app.library.meta(a)["approved"] == {"run": 1, "try": 1}
    assert (app.gallery_out / f"{FP_23}.webp").is_file()
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert app.library.runs(b) == [1, 2]
    assert len(app.library.tries(b, 2)) == 1  # redos are one try
    # approved items are never redone, even if asked
    again = client.post("/api/review/bulk", json={"approve": [], "redo": [a]}, headers=HEADERS)
    assert again.json() == {"approved": 0, "queued": 0, "aside": 0}
    assert app.library.runs(a) == [1]


def test_set_aside_items_leave_the_queue_until_put_back(server):
    client, app, model = server
    a = add_nft(client, id=FP_23).json()["id"]
    b = add_nft(client, id=FP_26).json()["id"]
    fraugify(client, a)
    fraugify(client, b)
    response = client.post(
        "/api/review/bulk", json={"approve": [b], "redo": [], "aside": [a]}, headers=HEADERS
    )
    assert response.json() == {"approved": 1, "queued": 0, "aside": 1}
    assert client.get("/api/review?status=pending").json()["items"] == []
    aside = client.get("/api/review?status=aside").json()
    assert [i["id"] for i in aside["items"]] == [a] and aside["counts"]["aside"] == 1
    assert "approved" not in app.library.meta(a)
    # still workable: a refine on a set-aside item is allowed
    assert fraugify(client, a, note="x").status_code == 200
    back = client.post(f"/api/memes/{a}/aside", json={"aside": False}, headers=HEADERS)
    assert back.status_code == 200, back.text
    assert [i["id"] for i in client.get("/api/review?status=pending").json()["items"]] == [a]


def test_gallery_lists_every_approved_pick(server):
    client, app, _ = server
    a = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, a)
    client.post(f"/api/memes/{a}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    gallery = client.get("/api/gallery").json()
    assert gallery["count"] == 1
    tile = gallery["items"][0]
    assert tile["id"] == a and tile["fingerprint"] == FP_23
    assert tile["full"].endswith("/runs/001/try-1.png") and tile["thumb"].startswith("/thumbs/")


def test_unlock_lets_the_owner_edit_again_and_keeps_the_old_pick_on_record(server):
    client, app, _ = server
    a = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, a)
    client.post(f"/api/memes/{a}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert client.post(f"/api/memes/{a}/unlock", json={}, headers=HEADERS).status_code == 200
    meta = app.library.meta(a)
    assert "approved" not in meta and meta["previously_approved"] == {"run": 1, "try": 1}
    assert (app.collection_out / f"{FP_23}.png").is_file()  # old image stays until re-approved
    assert json.loads(app.picks_file.read_text()) == {}
    assert fraugify(client, a, note="slimmer arms").status_code == 200  # editable again
    assert (
        client.post(
            f"/api/memes/{a}/approve", json={"run": 2, "try": 1}, headers=HEADERS
        ).status_code
        == 200
    )
    assert json.loads(app.picks_file.read_text())[FP_23]["run"] == 2


def test_skin_edits_make_one_try_and_memes_keep_three(server):
    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)  # first SKIN run from the page: one try
    fraugify(client, item, note="slimmer arms")
    client.post(
        f"/api/memes/{item}/runs",
        json={"note": "no tag", "refine": {"run": 1, "try": 1}},
        headers=HEADERS,
    )
    client.post(f"/api/memes/{item}/restart", json={}, headers=HEADERS)
    for number in app.library.runs(item):
        assert len(app.library.tries(item, number)) == 1
    meme = upload(client).json()["id"]
    assert len(fraugify(client, meme).json()["tries"]) == 3
    assert client.get("/api/state").json()["skin_run_cost_usd"] == pytest.approx(0.07)


def test_search_filters_every_review_view_by_any_part_of_the_asset_id(server):
    client, app, _ = server
    a = add_nft(client, id=FP_23).json()["id"]
    b = add_nft(client, id=FP_26).json()["id"]
    fraugify(client, a)
    fraugify(client, b)
    assert len(client.get("/api/review?status=pending").json()["items"]) == 2
    hit = client.get(f"/api/review?status=pending&q={FP_23[6:14].upper()}").json()
    assert [i["id"] for i in hit["items"]] == [a] and hit["matching"] == 1
    by_hex = client.get(f"/api/review?status=pending&q={NAME_26[-6:]}").json()
    assert [i["id"] for i in by_hex["items"]] == [b]
    client.post(f"/api/memes/{a}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert client.get(f"/api/gallery?q={FP_23[-5:]}").json()["count"] == 1
    assert client.get("/api/gallery?q=zzzzzz").json()["count"] == 0


def test_rerun_aside_gives_each_a_fresh_try_and_returns_it_to_review(server):
    import time

    client, app, _ = server
    a = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, a)
    client.post("/api/review/bulk", json={"approve": [], "redo": [], "aside": [a]}, headers=HEADERS)
    response = client.post("/api/review/rerun-aside", json={}, headers=HEADERS)
    assert response.json() == {"queued": 1}
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert app.library.runs(a) == [1, 2]
    assert "aside" not in app.library.meta(a)
    assert [i["id"] for i in client.get("/api/review?status=pending").json()["items"]] == [a]


def test_rerun_aside_failure_keeps_it_set_aside(server):
    import time

    client, app, model = server
    a = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, a)
    client.post("/api/review/bulk", json={"approve": [], "redo": [], "aside": [a]}, headers=HEADERS)
    model.fail_with = RuntimeError("fal balance is empty")
    client.post("/api/review/rerun-aside", json={}, headers=HEADERS)
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert app.library.meta(a).get("aside") is True


def test_reject_reasons_steer_the_redo_and_are_recorded(server):
    import time

    client, app, model = server
    seen = []
    original = type(model).__call__

    def spy(self, images, prompt, n, shape="auto"):
        seen.append(prompt)
        return original(self, images, prompt, n, shape)

    model.__class__ = type("Spy", (type(model),), {"__call__": spy})
    a = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, a)
    client.post(
        "/api/review/bulk",
        json={"approve": [], "redo": [a], "reasons": {a: ["ears", "muzzle", "bogus"]}},
        headers=HEADERS,
    )
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert "Absolutely no ears" in seen[-1] and "muzzle" in seen[-1]
    rejects = app.library.meta(a)["rejects"]
    assert rejects == [{"run": 1, "reasons": ["ears", "muzzle"]}]


def upload_skin(client, name="my guy.png"):
    return client.post("/api/skins", content=png_bytes(), headers={**HEADERS, "X-Filename": name})


def test_an_uploaded_character_becomes_a_skin_that_stays_local(server):
    client, app, _ = server
    item = upload_skin(client).json()["id"]
    assert app.library.meta(item) == {"kind": "skin", "source": "upload", "traits": []}
    assert fraugify(client, item).status_code == 200
    response = client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert (app.mine_out / f"{item}.png").is_file()
    assert not app.gallery_out.exists() or not list(app.gallery_out.iterdir())
    assert not list(app.collection_out.glob("*.png"))  # the shared collection folder
    assert json.loads(app.picks_file.read_text()) == {}


def test_review_shows_claudes_verdict_for_the_run_on_show(server):
    from fraug.prescreen import record as record_verdict

    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    record_verdict(app.library, item, run=1, try_number=1, verdict="redo", reasons=["eyes"])
    [shown] = client.get("/api/review?status=pending").json()["items"]
    assert shown["prescreen"]["verdict"] == "redo" and shown["prescreen"]["reasons"] == ["eyes"]
    fraugify(client, item)  # a new run: the old verdict no longer applies
    [shown] = client.get("/api/review?status=pending").json()["items"]
    assert shown["prescreen"] is None


def _guide(app, traits):
    app.guide_file.parent.mkdir(parents=True, exist_ok=True)
    app.guide_file.write_text(
        json.dumps(
            {
                "general": {"Head": "faces"},
                "traits": {
                    t: {"good": "g", "bad": "b", "refs": [], "by": "claude"} for t in traits
                },
            }
        )
    )


def test_trait_picker_offers_approved_skins_and_saves_the_owners_pick(server):
    client, app, _ = server
    _guide(app, ["Open Eyes", "Snorkel"])
    item = add_nft(client, id=FP_23).json()["id"]  # traits: Rat, Purple Background, Open Eyes
    fraugify(client, item)
    other = add_nft(client, id=FP_26).json()["id"]
    fraugify(client, other)  # not approved: never offered
    client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert client.get("/traits").status_code == 200
    traits = {t["name"]: t for t in client.get("/api/traits").json()["traits"]}
    assert [c["item"] for c in traits["Open Eyes"]["candidates"]] == [item]
    assert traits["Snorkel"]["candidates"] == []
    pick = {"trait": "Open Eyes", "item": item}
    assert client.post("/api/traits/pick", json=pick, headers=HEADERS).json()["refs"] == [item]
    saved = json.loads(app.guide_file.read_text())["traits"]["Open Eyes"]
    assert saved["refs"] == [item] and saved["by"] == "owner"
    again = client.post("/api/traits/pick", json=pick, headers=HEADERS)  # a second click unpicks
    assert again.json()["refs"] == []
    client.post("/api/traits/pick", json=pick, headers=HEADERS)
    bad = {"trait": "Open Eyes", "item": other}
    assert client.post("/api/traits/pick", json=bad, headers=HEADERS).status_code == 400
    assert client.post("/api/traits/pick", json=pick).status_code == 403  # pages elsewhere can't
    cleared = client.post(
        "/api/traits/pick", json={"trait": "Open Eyes", "item": None}, headers=HEADERS
    )
    assert cleared.json()["refs"] == []


def test_skin_prompt_can_be_read_edited_and_sent(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    shown = client.get(f"/api/memes/{item}/prompt").json()
    assert "fraug" in shown["current"] and shown["last"] is None  # no run yet
    fraugify(client, item)
    assert client.get(f"/api/memes/{item}/prompt").json()["last"] == shown["current"]
    edited = shown["current"] + " Give fraug a tiny party hat."
    body = {"prompt": edited, "note": "party"}
    assert client.post(f"/api/memes/{item}/runs", json=body, headers=HEADERS).status_code == 200
    assert model.prompts[-1] == edited
    run = app.library.run_dir(item, 2)
    assert (run / "prompt.txt").read_text() == edited
    assert (run / "note.txt").read_text() == "[edited prompt] party"
    refine = {"prompt": edited, "refine": {"run": 1, "try": 1}}
    assert client.post(f"/api/memes/{item}/runs", json=refine, headers=HEADERS).status_code == 400
