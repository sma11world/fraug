"""The engine: any character, both modes, one cap, runs saved whole; every model is fake."""

import json
import threading
from datetime import date, datetime
from pathlib import Path

import pytest
from conftest import FIRST_POLICY, add_nft, copy_character, png_bytes
from fake_chain import FP_23, NAME_23
from PIL import Image

from fraug.character import load_character, load_default
from fraug.engine import (
    CapReached,
    Config,
    Engine,
    Job,
    Library,
    Locked,
    ModelResult,
    Preview,
)
from fraug.engine.budget import read_spend, record
from fraug.sources import upload

NOW = datetime(2026, 11, 25, 9, 0)


def run(
    library,
    meme_id,
    *,
    note,
    config,
    ledger,
    call_model,
    now=None,
    chosen_fraug=None,
    refine=None,
    prompt=None,
):
    """The V1 call shape, kept so these tests read as they did: one Engine.run of one Job."""
    engine = Engine(
        character=load_default(), config=config, library=library, ledger=ledger, model=call_model
    )
    job = Job(meme_id, note=note, look=chosen_fraug, refine=refine, prompt=prompt)
    return engine.run(job, now=now)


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


def test_config_takes_the_characters_references(tmp_path, tmp_character):
    root, load_character = tmp_character
    (tmp_path / "config.json").write_text(
        json.dumps({"model": "x", "price_per_image_usd": 0.04, "tries_per_run": 3})
    )
    config = Config.load(tmp_path / "config.json", cap_usd=12.0, character=load_character(root))
    assert config.references == [root / "refs" / "robot.png"]
    assert config.monthly_cap_usd == 12.0


def test_fal_response_parsing_needs_no_network():
    from fraug.engine.fal import image_urls_from

    assert image_urls_from({"images": [{"url": "a"}, {"url": "b"}]}) == ["a", "b"]
    assert image_urls_from({}) == []


def test_each_candidate_model_gets_its_own_arguments():
    from fraug.engine.fal import ARGUMENT_BUILDERS, generic_args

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
    from fraug.engine.fal import flux2_size

    size = flux2_size((1062, 576))
    assert size["width"] % 16 == 0 and size["height"] % 16 == 0
    assert abs(size["width"] / size["height"] - 1062 / 576) < 0.05
    assert 0.9e6 < size["width"] * size["height"] < 1.1e6
    assert flux2_size((288, 288)) == {"width": 1024, "height": 1024}


def test_square_shape_asks_each_model_for_a_square():
    from fraug.engine.fal import flux2_args, gpt_image_args, nano_banana_args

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
    item = add_nft(
        library,
        png_bytes(),
        fingerprint="asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p",
        unit=FIRST_POLICY + "00" * 10,
        traits=["Antenna", "Open Eyes"],
        today=date(2026, 11, 25),
    )
    model = FakeModel()
    ledger = tmp_path / "ledger.jsonl"
    run(library, item, note="", config=config, ledger=ledger, call_model=model, now=NOW)
    images, prompt, _ = model.calls[0]
    assert model.shapes == ["square"]
    assert images == [ref, library.input_path(item)]  # fraug is the base, the NFT comes last
    assert "Image 2 is a toy figure from an NFT collection" in prompt
    assert "Antenna, Open Eyes" in prompt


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
    item = add_nft(
        library,
        png_bytes(),
        fingerprint="asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p",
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
    from fraug.engine.fal import gpt_image_args, nano_banana_args

    assert gpt_image_args("p", ["u"], 1, (1, 1), "9:16")["image_size"] == {
        "width": 768,
        "height": 1360,
    }
    assert gpt_image_args("p", ["u"], 1, (1, 1), "16:9")["image_size"]["width"] == 1360
    assert nano_banana_args("p", ["u"], 1, (1, 1), "9:16")["aspect_ratio"] == "9:16"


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
        tmp_path,
        lambda lib: lib.add_subject(upload(png_bytes()), filename="my guy.png", today=date.today()),
    )
    assert shapes == ["square"]
    assert "Image 2 is a character: an NFT, a toy, a drawing" in prompt
    assert "toy figure from" not in prompt and "robo" in prompt and "profile picture" in prompt


def test_an_nft_from_another_collection_gets_the_neutral_wording(tmp_path):
    prompt, _ = _skin_prompt(
        tmp_path,
        lambda lib: add_nft(
            lib, png_bytes(), fingerprint="asset1x", unit="ab" * 30, traits=[], today=date.today()
        ),
    )
    assert "Image 2 is a character from an NFT collection" in prompt


def test_your_own_pictures_replace_the_shared_reference(tmp_path, tmp_character):
    root, load_character = tmp_character
    (tmp_path / "config.json").write_text(
        json.dumps({"model": "m", "price_per_image_usd": 0.04, "tries_per_run": 1})
    )
    shared = Config.load(tmp_path / "config.json", cap_usd=5, character=load_character(root))
    assert [p.name for p in shared.references] == ["robot.png"]
    mine = root / "refs" / "mine"
    mine.mkdir()
    (mine / "notes.txt").write_text("not an image")
    (mine / "b.webp").write_bytes(png_bytes(fmt="WEBP"))
    (mine / "a.png").write_bytes(png_bytes())
    own = Config.load(tmp_path / "config.json", cap_usd=5, character=load_character(root))
    assert [p.name for p in own.references] == ["a.png", "b.webp"]


# === Engine on its own: any character, preview equals what's sent, one shared cap ===

LATER = datetime(2026, 12, 15, 9, 0)
ROBOT = Path(__file__).resolve().parent / "fixtures" / "characters" / "robot"


class Recorder:
    """A fake image model that remembers exactly what it was sent."""

    def __init__(self, during=None):
        self.sent = []
        self.during = during  # called while the "model" is working (for overlap tests)

    def __call__(self, images, prompt, num_images, shape="auto"):
        self.sent.append((tuple(images), prompt, num_images, shape))
        if self.during:
            self.during()
        return ModelResult(images=[png_bytes(color=(i * 50, 0, 0)) for i in range(num_images)])


def make_engine(tmp_path, character, *, model=None, make_model=None, cap=20.0, price=0.1):
    config = Config(
        model="fake/model",
        price_per_image_usd=price,
        tries_per_run=3,
        monthly_cap_usd=cap,
        references=list(character.references),
    )
    return Engine(
        character=character,
        config=config,
        library=Library(tmp_path / "library"),
        ledger=tmp_path / "data" / "ledger.jsonl",
        model=model,
        make_model=make_model,
    )


def add_pfp(engine, traits=("Antenna", "Laser Eyes")):
    return add_nft(
        engine.library,
        png_bytes(size=(80, 80)),
        fingerprint=FP_23,
        unit=FIRST_POLICY + NAME_23,
        traits=list(traits),
        today=date(2026, 12, 15),
    )


def add_meme(engine):
    return engine.library.add_meme(png_bytes(), "cat.png", today=date(2026, 12, 15))


def sent_matches(preview: Preview, sent) -> bool:
    return sent == (preview.images, preview.prompt, preview.tries, preview.shape)


def test_any_character_makes_a_pfp_and_a_meme(tmp_path):
    robot = load_character(ROBOT)
    model = Recorder()
    engine = make_engine(tmp_path, robot, model=model)
    pfp = engine.run(Job(add_pfp(engine)), now=LATER)
    meme = engine.run(Job(add_meme(engine)), now=LATER)
    assert len(pfp.tries) == 3 and len(meme.tries) == 3
    for _, prompt, _, _ in model.sent:
        assert "robo" in prompt
    # the robot has no meme templates: the engine's defaults, filled from its name and description
    assert "a small tin wind-up robot" in model.sent[1][1]
    assert engine.preview(Job(meme.item)).mode == "meme"
    assert engine.preview(Job(pfp.item)).mode == "pfp"


def test_preview_is_exactly_what_every_kind_of_run_sends(tmp_path):
    model = Recorder()
    engine = make_engine(tmp_path, load_default(), model=model)
    pfp, meme = add_pfp(engine), add_meme(engine)
    first = engine.run(Job(pfp), now=LATER)  # gives refine a try to edit
    look = first.tries[0]
    jobs = [
        Job(pfp, note="greener", tries=1),
        Job(pfp, prompt="draw it exactly like this", note="mine"),
        Job(meme, note="keep the caption"),
        Job(meme, look=look),
        Job(pfp, refine=(1, 2), note="smaller hat"),
        Job(meme, look=look, refine=None, tries=2),
    ]
    for job in jobs:
        shown = engine.preview(job)
        engine.run(job, now=LATER)
        assert sent_matches(shown, model.sent[-1]), job
        saved = engine.library.run_dir(job.item, engine.library.runs(job.item)[-1])
        assert (saved / "prompt.txt").read_text() == shown.prompt
        assert (saved / "note.txt").read_text() == shown.note
        assert (saved / "fraug.png").exists() == (shown.look is not None)


def test_preview_never_spends_or_writes(tmp_path):
    def no_model():
        raise AssertionError("a preview must not build the model")

    engine = make_engine(tmp_path, load_default(), make_model=no_model)
    pfp, meme = add_pfp(engine), add_meme(engine)
    before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
    for job in (Job(pfp), Job(meme), Job(pfp, prompt="edited")):
        engine.preview(job)
    assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before
    assert not engine.ledger.exists()


def test_an_approved_item_can_be_previewed_but_not_run(tmp_path):
    engine = make_engine(tmp_path, load_default(), model=Recorder())
    item = add_pfp(engine)
    engine.run(Job(item), now=LATER)
    engine.library.approve(item, 1, 1, tmp_path / "out")
    assert engine.preview(Job(item)).prompt  # the page still shows an approved SKIN's prompt
    with pytest.raises(Locked):
        engine.run(Job(item), now=LATER)


def test_two_engines_share_one_cap(tmp_path):
    """Bake-off runs one engine per model: their reservations add up against one cap."""
    robot = load_default()
    outcome = {}
    other = make_engine(tmp_path / "b", robot, model=Recorder(), cap=0.5, price=0.1)
    other.ledger = tmp_path / "data" / "ledger.jsonl"  # the same ledger, as in a real repo
    other_item = add_meme(other)

    def second_run_while_first_is_in_flight():
        try:
            other.run(Job(other_item), now=LATER)  # 0.30 more on top of 0.30 reserved > 0.50
        except CapReached as error:
            outcome["refused"] = str(error)

    first = make_engine(
        tmp_path,
        robot,
        model=Recorder(during=second_run_while_first_is_in_flight),
        cap=0.5,
        price=0.1,
    )
    first.run(Job(add_meme(first)), now=LATER)
    assert "refused" in outcome
    assert other.library.runs(other_item) == []


def test_the_model_is_made_on_the_first_paid_run_and_only_once(tmp_path):
    made = []
    lock = threading.Lock()

    def make():
        with lock:
            made.append(1)
        return Recorder()

    engine = make_engine(tmp_path, load_default(), make_model=make)
    item = add_meme(engine)
    engine.preview(Job(item))
    assert made == []
    engine.run(Job(item), now=LATER)
    engine.run(Job(item), now=LATER)
    assert made == [1]


def test_an_engine_needs_exactly_one_way_to_get_its_model(tmp_path):
    with pytest.raises(TypeError):
        make_engine(tmp_path, load_default())
    with pytest.raises(TypeError):
        make_engine(tmp_path, load_default(), model=Recorder(), make_model=Recorder)


def test_engine_load_builds_the_real_setup_without_reaching_fal(tmp_path, monkeypatch):
    import shutil

    from fraug.engine.settings import init

    repo = Path(__file__).resolve().parents[1]
    copy_character(tmp_path / "character")
    shutil.copy(repo / "config.json", tmp_path / "config.json")
    init(tmp_path, cap=7.0, workers=2, key="test-key-not-real")
    engine = Engine.load(tmp_path)
    assert engine.config.monthly_cap_usd == 7.0
    assert engine.character.name == load_default().name
    assert engine.library.root == tmp_path / "library"
    assert engine._model is None  # fal is only built on the first paid run


def test_the_engine_has_no_character_of_its_own_and_never_imports_fal_on_load():
    import ast

    engine_dir = Path(__file__).resolve().parents[1] / "src" / "fraug" / "engine"
    for path in sorted(engine_dir.glob("*.py")):
        tree = ast.parse(path.read_text())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        assert "load_default" not in names, f"{path.name} reaches for the default character"
        top = [n for n in tree.body if isinstance(n, ast.Import | ast.ImportFrom)]
        modules = {getattr(n, "module", None) for n in top} | {
            a.name for n in top if isinstance(n, ast.Import) for a in n.names
        }
        assert "fraug.engine.fal" not in modules, f"{path.name} imports fal on load"
        assert "fraug.generate" not in modules, f"{path.name} depends on the V1 wrapper"


def test_the_engine_adds_any_subject_or_a_meme_for_free(tmp_path):
    from fraug.sources import upload

    engine = make_engine(tmp_path, load_default(), make_model=lambda: Recorder())
    mine = engine.add(upload(png_bytes()), filename="toy.png", today=date(2026, 12, 15))
    meme = engine.add_meme(png_bytes(), "cat.png", today=date(2026, 12, 15))
    assert engine.preview(Job(mine)).mode == "pfp"
    assert engine.preview(Job(meme)).mode == "meme"
    assert engine._model is None and not engine.ledger.exists()
