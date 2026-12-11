import json
from datetime import date, datetime

import pytest
from conftest import png_bytes
from PIL import Image

from fraug.budget import read_spend, record
from fraug.generate import CapReached, Config, ModelResult, run
from fraug.library import Library
from fraug.nft import POLICY_ID

NOW = datetime(2026, 11, 25, 9, 0)


@pytest.fixture
def setup(tmp_path, meme_png):
    ref = tmp_path / "refs" / "fraug.png"
    ref.parent.mkdir()
    ref.write_bytes(png_bytes(color=(40, 160, 60)))
    config = Config(
        model="fake/model",
        price_per_image_usd=0.1,
        tries_per_run=3,
        monthly_cap_usd=20.0,
        references=[ref],
    )
    library = Library(tmp_path / "library")
    meme_id = library.add_meme(meme_png, "cat.png", today=date(2026, 11, 25))
    return config, library, meme_id, tmp_path / "data" / "ledger.jsonl"


class FakeModel:
    def __init__(self, fmt="JPEG"):
        self.calls = []
        self.shapes = []
        self.fmt = fmt

    def __call__(self, images, prompt, num_images, shape="auto"):
        self.calls.append((images, prompt, num_images))
        self.shapes.append(shape)
        tries = [png_bytes(color=(i * 60, 0, 0), fmt=self.fmt) for i in range(num_images)]
        return ModelResult(images=tries, raw={"seed": 7})


def go(setup, model, note=""):
    config, library, meme_id, ledger = setup
    return run(library, meme_id, note=note, config=config, ledger=ledger, call_model=model, now=NOW)


def test_a_run_saves_three_png_tries_the_note_and_the_response(setup):
    model = FakeModel()
    result = go(setup, model, note="keep the caption")
    _, library, meme_id, _ = setup
    run_dir = library.run_dir(meme_id, 1)
    assert result.run == 1
    assert [p.name for p in result.tries] == ["try-1.png", "try-2.png", "try-3.png"]
    for path in result.tries:
        assert path.parent == run_dir
        with Image.open(path) as image:
            assert image.format == "PNG"
    assert (run_dir / "note.txt").read_text() == "keep the caption"
    assert json.loads((run_dir / "response.json").read_text()) == {"seed": 7}


def test_model_gets_the_meme_first_then_the_references(setup):
    config, library, meme_id, _ = setup
    model = FakeModel()
    go(setup, model, note="tiny fraug")
    images, prompt, num_images = model.calls[0]
    assert images == [library.input_path(meme_id), *config.references]
    assert prompt.endswith("tiny fraug")
    assert num_images == 3


def test_a_run_writes_one_ledger_line_for_what_came_back(setup):
    config, _, meme_id, ledger = setup
    result = go(setup, FakeModel())
    assert result.cost_usd == pytest.approx(0.3)
    lines = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert len(lines) == 1
    assert lines[0]["images"] == 3
    assert lines[0]["meme"] == meme_id
    assert lines[0]["model"] == "fake/model"


def test_second_run_is_numbered_two(setup):
    go(setup, FakeModel())
    assert go(setup, FakeModel()).run == 2


def test_cap_refusal_writes_nothing_and_never_calls_the_model(setup):
    _, library, meme_id, ledger = setup
    record(ledger, now=NOW, model="m", images=1, cost_usd=19.8)
    model = FakeModel()
    with pytest.raises(CapReached, match=r"\$0\.20 left"):
        go(setup, model)
    assert model.calls == []
    assert not (library.meme_dir(meme_id) / "runs").exists()
    assert read_spend(ledger, cap_usd=20.0, now=NOW).spent_usd == pytest.approx(19.8)


def test_failing_model_leaves_no_run_folder_and_costs_nothing(setup):
    _, library, meme_id, ledger = setup

    def broken(images, prompt, num_images, shape="auto"):
        raise TimeoutError("fal timed out")

    with pytest.raises(TimeoutError):
        go(setup, broken)
    runs = library.meme_dir(meme_id) / "runs"
    assert not runs.exists() or not any(runs.iterdir())
    assert not ledger.exists()
    assert library.next_run(meme_id) == 1


def test_unreadable_image_from_the_model_is_still_paid_for(setup):
    _, library, meme_id, ledger = setup

    def garbage(images, prompt, num_images, shape="auto"):
        return ModelResult(images=[b"not an image"] * num_images, raw={})

    with pytest.raises(ValueError):
        go(setup, garbage)
    assert read_spend(ledger, cap_usd=20.0, now=NOW).spent_usd == pytest.approx(0.3)
    runs = library.meme_dir(meme_id) / "runs"
    assert not runs.exists() or not any(runs.iterdir())


def test_config_loads_relative_reference_paths(tmp_path):
    (tmp_path / "config.json").write_text(
        json.dumps(
            {
                "model": "x",
                "price_per_image_usd": 0.04,
                "tries_per_run": 3,
                "references": ["refs/a.png"],
            }
        )
    )
    config = Config.load(tmp_path / "config.json", cap_usd=12.0)
    assert config.references == [tmp_path / "refs" / "a.png"]
    assert config.monthly_cap_usd == 12.0


def test_fal_response_parsing_needs_no_network():
    from fraug.fal_model import image_urls_from

    assert image_urls_from({"images": [{"url": "a"}, {"url": "b"}]}) == ["a", "b"]
    assert image_urls_from({}) == []


def test_each_candidate_model_gets_its_own_arguments():
    from fraug.fal_model import ARGUMENT_BUILDERS, generic_args

    for model, build in ARGUMENT_BUILDERS.items():
        args = build("p", ["u1", "u2"], 3, (686, 506), "auto")
        assert args["prompt"] == "p", model
        assert args["image_urls"] == ["u1", "u2"], model
        assert args["num_images"] == 3, model
    assert generic_args("p", ["u"], 1, (1, 1), "auto") == {
        "prompt": "p",
        "image_urls": ["u"],
        "num_images": 1,
    }


def test_flux2_size_keeps_the_meme_shape_at_about_one_megapixel():
    from fraug.fal_model import flux2_size

    size = flux2_size((1062, 576))
    assert size["width"] % 16 == 0 and size["height"] % 16 == 0
    assert abs(size["width"] / size["height"] - 1062 / 576) < 0.05
    assert 0.9e6 < size["width"] * size["height"] < 1.1e6
    assert flux2_size((288, 288)) == {"width": 1024, "height": 1024}


def test_square_shape_asks_each_model_for_a_square():
    from fraug.fal_model import flux2_args, gpt_image_args, nano_banana_args

    square = {"width": 1024, "height": 1024}
    assert gpt_image_args("p", ["u"], 3, (686, 506), "square")["image_size"] == square
    assert gpt_image_args("p", ["u"], 3, (686, 506), "auto")["image_size"] == "auto"
    assert nano_banana_args("p", ["u"], 3, (686, 506), "square")["aspect_ratio"] == "1:1"
    assert flux2_args("p", ["u"], 3, (686, 506), "square")["image_size"] == square


def test_memes_run_in_their_own_shape(setup):
    model = FakeModel()
    go(setup, model)
    assert model.shapes == ["auto"]


def test_nft_items_mutate_the_fraug_base_in_a_square(tmp_path):
    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    config = Config("fake/model", 0.07, 3, 20.0, [ref])
    library = Library(tmp_path / "library")
    item = library.add_nft(
        png_bytes(),
        fingerprint="asset1l53rz8mh9f7wt2jrt78kxeppgp3gh3cnrmjcrl",
        unit=POLICY_ID + "00" * 10,
        traits=["Rat", "Open Eyes"],
        today=date(2026, 11, 25),
    )
    model = FakeModel()
    ledger = tmp_path / "ledger.jsonl"
    run(library, item, note="", config=config, ledger=ledger, call_model=model, now=NOW)
    images, prompt, _ = model.calls[0]
    assert model.shapes == ["square"]
    assert images == [ref, library.input_path(item)]  # fraug is the base, the NFT comes last
    assert "mutation" in prompt.lower()
    assert "Image 2 is a 3D toy figure" in prompt
    assert "Rat, Open Eyes" in prompt


def test_a_chosen_fraug_replaces_the_references_for_memes(setup, tmp_path):
    config, library, meme_id, ledger = setup
    chosen = tmp_path / "my-fraug.png"
    chosen.write_bytes(png_bytes(color=(250, 0, 250)))
    model = FakeModel()
    result = run(
        library,
        meme_id,
        note="",
        config=config,
        ledger=ledger,
        call_model=model,
        now=NOW,
        chosen_fraug=chosen,
    )
    images, prompt, _ = model.calls[0]
    assert images == [library.input_path(meme_id), chosen]
    assert "exact" in prompt
    saved = library.run_dir(meme_id, result.run) / "fraug.png"
    assert saved.read_bytes() == chosen.read_bytes()  # each run keeps the fraug it used


def test_skins_ignore_the_chosen_fraug(tmp_path):
    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    chosen = tmp_path / "my-fraug.png"
    chosen.write_bytes(png_bytes(color=(250, 0, 250)))
    config = Config("fake/model", 0.07, 3, 20.0, [ref])
    library = Library(tmp_path / "library")
    item = library.add_nft(
        png_bytes(),
        fingerprint="asset1l53rz8mh9f7wt2jrt78kxeppgp3gh3cnrmjcrl",
        unit="e97a",
        traits=[],
        today=date(2026, 11, 25),
    )
    model = FakeModel()
    run(
        library,
        item,
        note="",
        config=config,
        ledger=tmp_path / "l.jsonl",
        call_model=model,
        now=NOW,
        chosen_fraug=chosen,
    )
    images, _, _ = model.calls[0]
    assert images == [ref, library.input_path(item)]


def test_portrait_and_landscape_shapes_have_fixed_sizes():
    from fraug.fal_model import gpt_image_args, nano_banana_args

    assert gpt_image_args("p", ["u"], 1, (1, 1), "9:16")["image_size"] == {
        "width": 768,
        "height": 1360,
    }
    assert gpt_image_args("p", ["u"], 1, (1, 1), "16:9")["image_size"]["width"] == 1360
    assert nano_banana_args("p", ["u"], 1, (1, 1), "9:16")["aspect_ratio"] == "9:16"


def test_paid_images_is_capped_and_logged(tmp_path):
    from fraug.generate import paid_images

    config = Config("fake/model", 0.07, 3, 0.25, [])
    ledger = tmp_path / "ledger.jsonl"
    out = paid_images(
        [],
        "p",
        tries=3,
        shape="9:16",
        config=config,
        ledger=ledger,
        call_model=FakeModel(),
        label="film:test",
        now=NOW,
    )
    assert len(out) == 3 and out[0][:4] == b"\x89PNG"
    assert json.loads(ledger.read_text())["meme"] == "film:test"
    with pytest.raises(CapReached):
        paid_images(
            [],
            "p",
            tries=3,
            shape="9:16",
            config=config,
            ledger=ledger,
            call_model=FakeModel(),
            label="film:test",
            now=NOW,
        )


def test_runs_overlap_but_the_cap_counts_runs_in_flight(tmp_path):
    import threading
    import time

    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    library = Library(tmp_path / "library")
    ids = [library.add_meme(png_bytes(), f"m{i}.png", today=date(2026, 11, 25)) for i in range(3)]
    ledger = tmp_path / "ledger.jsonl"
    config = Config("fake/model", 0.1, 3, 0.65, [ref])  # room for two runs, not three
    started = threading.Barrier(2, timeout=5)

    def slow(images, prompt, n, shape="auto"):
        started.wait()  # two runs are inside the model call at the same time
        time.sleep(0.2)
        return ModelResult(images=[png_bytes() for _ in range(n)])

    outcomes = {}

    def go_one(meme_id):
        try:
            run(library, meme_id, note="", config=config, ledger=ledger, call_model=slow, now=NOW)
            outcomes[meme_id] = "ok"
        except CapReached:
            outcomes[meme_id] = "cap"

    threads = [threading.Thread(target=go_one, args=(i,)) for i in ids[:2]]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes.values()) == ["ok", "ok"]
    go_one(ids[2])
    assert outcomes[ids[2]] == "cap"
    assert read_spend(ledger, cap_usd=0.65, now=NOW).spent_usd == pytest.approx(0.6)


def _skin_prompt(tmp_path, add):
    ref = tmp_path / "fraug.png"
    ref.write_bytes(png_bytes())
    library = Library(tmp_path / "library")
    item = add(library)
    model = FakeModel()
    config = Config("fake/model", 0.07, 1, 20.0, [ref])
    run(library, item, note="", config=config, ledger=tmp_path / "l.jsonl", call_model=model)
    return model.calls[0][1], model.shapes


def test_an_uploaded_character_still_becomes_a_fraug_pfp(tmp_path):
    prompt, shapes = _skin_prompt(
        tmp_path, lambda lib: lib.add_skin_image(png_bytes(), "my guy.png", today=date.today())
    )
    assert shapes == ["square"]
    assert "Image 2 is a character: an NFT, a toy, a drawing" in prompt
    assert "3D toy figure" not in prompt and "new fraug profile picture" in prompt


def test_an_nft_from_another_collection_gets_the_neutral_wording(tmp_path):
    prompt, _ = _skin_prompt(
        tmp_path,
        lambda lib: lib.add_nft(
            png_bytes(), fingerprint="asset1x", unit="ab" * 30, traits=[], today=date.today()
        ),
    )
    assert "Image 2 is a character from an NFT collection" in prompt


def test_your_own_fraug_pictures_replace_the_shared_reference(tmp_path):
    (tmp_path / "refs").mkdir()
    (tmp_path / "refs" / "fraug-original.png").write_bytes(png_bytes())
    data = {"model": "m", "price_per_image_usd": 0.04, "tries_per_run": 1}
    (tmp_path / "config.json").write_text(
        json.dumps({**data, "references": ["refs/fraug-original.png"]})
    )
    shared = Config.load(tmp_path / "config.json", cap_usd=5)
    assert [p.name for p in shared.references] == ["fraug-original.png"]
    mine = tmp_path / "refs" / "mine"
    mine.mkdir()
    (mine / "notes.txt").write_text("not an image")
    (mine / "b.webp").write_bytes(png_bytes(fmt="WEBP"))
    (mine / "a.png").write_bytes(png_bytes())
    own = Config.load(tmp_path / "config.json", cap_usd=5)
    assert [p.name for p in own.references] == ["a.png", "b.webp"]
