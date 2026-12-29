import json
from datetime import datetime

import pytest
from conftest import FIRST_POLICY, png_bytes, serving
from fake_chain import FP_23, FP_26, NAME_23, NAME_26, FakeChain

from fraug.engine import Config, ModelResult
from fraug.engine.budget import record
from fraug.gallery import Gallery, Pick
from fraug.sources.cardano import Collection
from fraug.surfaces.page import App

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
            tmp_path / "skin",
            policy=FIRST_POLICY,
            get_json=FakeChain().get_json,
            get_bytes=FakeChain().get_bytes,
        ),
    )
    with serving(app) as client:
        yield client, app, model


def first(app):
    """The first collection's gallery in this test's own repo."""
    return Gallery.at(FIRST_POLICY[:8], app.root)


def pngs(app):
    return app.root / "collection" / "skins" / FIRST_POLICY[:8]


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
    ids = [add_nft(client, id=x).json()["id"] for x in (FP_23, FIRST_POLICY + NAME_23, NAME_23)]
    assert len(set(ids)) == 1
    assert ids[0].endswith(FP_23)
    item = client.get("/api/state").json()["memes"][0]
    assert item["kind"] == "skin"
    assert item["fingerprint"] == FP_23
    assert item["unit"] == FIRST_POLICY + NAME_23


def test_nft_state_shows_no_readable_name_or_traits(server):
    client, _, _ = server
    add_nft(client, id=FP_23)
    text = client.get("/api/state").text
    assert "Figure" not in text
    assert "Antenna" not in text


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
    assert (pngs(app) / f"{FP_23}.png").is_file()
    assert (first(app).pictures / f"{FP_23}.webp").is_file()  # the web copy that goes in git


def test_approving_keeps_picks_made_on_other_machines(server):
    client, app, _ = server
    first(app).picks_file.parent.mkdir(parents=True, exist_ok=True)
    theirs = {"item": "2026-01-01-elsewhere", "run": 1, "try": 1}
    first(app).picks_file.write_text(json.dumps({FP_26: theirs}))
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert json.loads(first(app).picks_file.read_text()) == {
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
    fraugify(client, item, note="more tin")
    runs = client.get("/api/review?status=pending").json()["items"][0]["runs"]
    assert [(r["run"], r["note"]) for r in runs] == [(2, "more tin"), (1, "")]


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
    fraugify(client, item, note="more tin")
    response = client.post(f"/api/memes/{item}/restart", json={}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert app.library.runs(item) == [3]
    assert (app.library.run_dir(item, 3) / "note.txt").read_text() == ""
    archives = list((app.library.meme_dir(item) / "runs-archive").iterdir())
    assert len(archives) == 1 and sorted(p.name for p in archives[0].iterdir()) == ["001", "002"]
    assert app.library.meta(item)["rejects"] == [
        {"run": 1, "reasons": [], "note": "more tin"},
        {"run": 2, "reasons": []},
    ]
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
    picks = json.loads(first(app).picks_file.read_text())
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
    assert response.json() == {"approved": 1, "queued": 1, "aside": 0, "already_shared": 0}
    assert app.library.meta(a)["approved"] == {"run": 1, "try": 1}
    assert (first(app).pictures / f"{FP_23}.webp").is_file()
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert app.library.runs(b) == [1, 2]
    assert len(app.library.tries(b, 2)) == 1  # redos are one try
    # approved items are never redone, even if asked
    again = client.post("/api/review/bulk", json={"approve": [], "redo": [a]}, headers=HEADERS)
    assert again.json() == {"approved": 0, "queued": 0, "aside": 0, "already_shared": 0}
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
    assert response.json() == {"approved": 1, "queued": 0, "aside": 1, "already_shared": 0}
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
    assert (pngs(app) / f"{FP_23}.png").is_file()  # old image stays until re-approved
    assert first(app).pick(FP_23) == Pick(a, 1, 1)  # and so do the shared copy and its entry
    first(app).fingerprints_file.write_text(f"{FP_23}\n")
    assert fraugify(client, a, note="slimmer arms").status_code == 200  # editable again
    assert (
        client.post(
            f"/api/memes/{a}/approve", json={"run": 2, "try": 1}, headers=HEADERS
        ).status_code
        == 200
    )
    assert first(app).pick(FP_23) == Pick(a, 2, 1)
    assert [p for p in first(app).check() if "EXIF" not in p] == []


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
        json={"approve": [], "redo": [a], "reasons": {a: ["rust", "bogus"]}},
        headers=HEADERS,
    )
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert "No rust anywhere." in seen[-1]
    rejects = app.library.meta(a)["rejects"]
    assert rejects == [{"run": 1, "reasons": ["rust"]}]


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
    assert not first(app).pictures.exists() or not list(first(app).pictures.iterdir())
    assert not list(pngs(app).glob("*.png"))  # the shared collection folder
    assert not first(app).picks_file.exists()


def test_review_shows_claudes_verdict_for_the_run_on_show(server):
    from fraug.teach.prescreen import record as record_verdict

    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    record_verdict(app.library, item, run=1, try_number=1, verdict="redo", reasons=["rust"])
    [shown] = client.get("/api/review?status=pending").json()["items"]
    assert shown["prescreen"]["verdict"] == "redo" and shown["prescreen"]["reasons"] == ["rust"]
    fraugify(client, item)  # a new run: the old verdict no longer applies
    [shown] = client.get("/api/review?status=pending").json()["items"]
    assert shown["prescreen"] is None


def test_skin_prompt_can_be_read_edited_and_sent(server):
    client, app, model = server
    item = add_nft(client, id=FP_23).json()["id"]
    shown = client.get(f"/api/memes/{item}/prompt").json()
    assert "robo" in shown["current"] and shown["last"] is None  # no run yet
    fraugify(client, item)
    assert client.get(f"/api/memes/{item}/prompt").json()["last"] == shown["current"]
    edited = shown["current"] + " Give robo a tiny party hat."
    body = {"prompt": edited, "note": "party"}
    assert client.post(f"/api/memes/{item}/runs", json=body, headers=HEADERS).status_code == 200
    assert model.prompts[-1] == edited
    run = app.library.run_dir(item, 2)
    assert (run / "prompt.txt").read_text() == edited
    assert (run / "note.txt").read_text() == "[edited prompt] party"
    refine = {"prompt": edited, "refine": {"run": 1, "try": 1}}
    assert client.post(f"/api/memes/{item}/runs", json=refine, headers=HEADERS).status_code == 400


def test_the_page_gets_every_character_word_and_its_colour_in_order(server):
    from fraug.character import load_default

    client, _, _ = server
    robot = load_default()
    words = client.get("/api/state").json()["character"]
    assert client.get("/api/character").json() == words
    assert [(r["key"], r["label"]) for r in words["reasons"]] == [
        (k, r.label) for k, r in robot.reasons.items()
    ]  # the chips, in rules.toml's order
    assert words["quick_notes"] == [{"label": q.label, "text": q.text} for q in robot.quick_notes]
    assert (words["plain"], words["accent"], words["note_example"]) == (
        "original tin robo",
        "#4a6fa5",
        robot.note_example,
    )


def test_background_redos_use_a_rule_changed_since_the_page_started(tmp_path, tmp_character):
    import time
    from dataclasses import replace

    from fraug.character import save_collection

    root, load = tmp_character
    robot, model = load(root), FakeModel()
    app = App(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=Config("fake/model", 0.07, 3, 20.0, list(robot.references)),
        call_model=model,
        character=robot,
    )
    item = app.add_skin_image(png_bytes(), "toy.png")["id"]
    app.fraugify(item, "")
    save_collection(root, replace(robot.collection, figure="a tin toy"))
    (root / "rules.toml").write_text(
        (root / "rules.toml").read_text().replace("Robot first:", "Robot always first:")
    )
    app.bulk_review([], [item])
    for _ in range(100):
        if not app.redoing:
            break
        time.sleep(0.05)
    assert model.calls == 2 and "Robot always first:" in model.prompts[-1]


# === the gallery already has one ===


def shared_elsewhere(app, tmp_path, fp=FP_23):
    picture = tmp_path / "theirs.png"
    picture.write_bytes(png_bytes(color=(9, 9, 200)))
    first(app).publish(fp, picture, Pick("2026-01-01-elsewhere", 1, 1))
    return first(app).picture(fp).read_bytes()


def test_approving_over_a_skin_made_elsewhere_changes_nothing(server, tmp_path):
    client, app, _ = server
    theirs = shared_elsewhere(app, tmp_path)
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    refused = client.post(f"/api/memes/{item}/approve", json={"run": 1, "try": 1}, headers=HEADERS)
    assert refused.status_code == 409 and "made elsewhere" in refused.json()["error"]
    assert "approved" not in app.library.meta(item)
    assert not pngs(app).exists() and first(app).picture(FP_23).read_bytes() == theirs
    assert client.get(refused.json()["shared"]).content == theirs  # shown beside your try
    for sneaky in ("yes", 1, None):
        body = {"run": 1, "try": 1, "replace": sneaky}
        again = client.post(f"/api/memes/{item}/approve", json=body, headers=HEADERS)
        assert again.status_code == 409
    body = {"run": 1, "try": 1, "replace": True}
    done = client.post(f"/api/memes/{item}/approve", json=body, headers=HEADERS)
    assert done.status_code == 200, done.text
    assert first(app).pick(FP_23) == Pick(item, 1, 1)
    assert first(app).picture(FP_23).read_bytes() != theirs


def test_bulk_approve_skips_skins_made_elsewhere_and_says_so(server, tmp_path):
    client, app, _ = server
    theirs = shared_elsewhere(app, tmp_path)
    items = [add_nft(client, id=fp).json()["id"] for fp in (FP_23, FP_26)]
    for item in items:
        fraugify(client, item)
    done = client.post("/api/review/bulk", json={"approve": items}, headers=HEADERS).json()
    assert done == {"approved": 1, "queued": 0, "aside": 0, "already_shared": 1}
    waiting = client.get("/api/review?status=pending").json()["items"]
    assert [i["id"] for i in waiting] == [items[0]]
    assert first(app).picture(FP_23).read_bytes() == theirs


# === the shared gallery on the page ===


def test_the_approved_view_shows_the_whole_shared_gallery(server, tmp_path):
    client, app, _ = server
    assert client.get("/api/gallery").json() == {"count": 0, "items": []}
    shared_elsewhere(app, tmp_path, FP_26)
    [theirs] = client.get("/api/gallery").json()["items"]  # with an empty library
    assert theirs["fingerprint"] == FP_26 and theirs["id"] is None and not theirs["local"]
    assert client.get(theirs["thumb"]).headers["content-type"] == "image/webp"
    mine = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, mine)
    app.approve(mine, 1, 1)
    toy = client.post("/api/skins", content=png_bytes(), headers={**HEADERS, "X-Filename": "t.png"})
    fraugify(client, toy.json()["id"])
    app.approve(toy.json()["id"], 1, 1)
    found = client.get("/api/gallery").json()
    assert found["count"] == 3 and found["items"][2]["fingerprint"] == FP_26  # yours first
    assert [t["local"] for t in found["items"] if t["id"] == toy.json()["id"]] == [True]
    paged = [client.get(f"/api/gallery?offset={n}&limit=1").json()["items"][0] for n in range(3)]
    assert paged == found["items"]
    assert client.get(f"/api/gallery?q={FP_26[-6:]}").json()["items"] == [theirs]


def test_a_skin_replaced_by_someone_else_shows_as_theirs(server, tmp_path):
    client, app, _ = server
    item = add_nft(client, id=FP_23).json()["id"]
    fraugify(client, item)
    app.approve(item, 1, 1)
    picture = tmp_path / "refs" / "fraug.png"
    first(app).publish(FP_23, picture, Pick("2027-01-01-x", 1, 1), replace=True)  # a git pull
    [tile] = client.get("/api/gallery").json()["items"]
    assert tile["full"].startswith("/gallery/")


def test_another_collections_gallery_never_shows(server, tmp_path):
    client, app, _ = server
    other = Gallery.at("cdcdcdcd", app.root)
    other.publish(FP_26, tmp_path / "refs" / "fraug.png", Pick("x", 1, 1))
    assert client.get("/api/gallery").json()["count"] == 0


def test_an_nft_with_a_shared_skin_says_so_before_paying(server, tmp_path):
    client, app, model = server
    shared_elsewhere(app, tmp_path)
    for fp in (FP_23, FP_26):
        add_nft(client, id=fp)
    client.post("/api/skins", content=png_bytes(), headers={**HEADERS, "X-Filename": "t.png"})
    shared = {m["fingerprint"]: m["shared"] for m in client.get("/api/state").json()["memes"]}
    assert shared == {FP_23: f"/gallery/{FIRST_POLICY[:8]}/{FP_23}.webp", FP_26: None, None: None}
    assert model.calls == 0
