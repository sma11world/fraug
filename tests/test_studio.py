"""Studio: every action a surface can ask for, and the errors it reports. Fake model and chain."""

import dataclasses
from datetime import date

import pytest
from conftest import FIRST_POLICY, png_bytes
from fake_chain import FP_23, FP_26, NAME_23, FakeChain

from fraug.character import load_default
from fraug.engine import Config, Engine, Library, ModelResult
from fraug.sources import Subject
from fraug.sources.cardano import Collection
from fraug.surfaces.studio import (
    CapReached,
    ChainUnreachable,
    Locked,
    ModelFailed,
    NotConfigured,
    NotFound,
    Studio,
)


class Model:
    def __init__(self, fail=None):
        self.sent, self.fail = [], fail

    def __call__(self, images, prompt, n, shape="auto"):
        if self.fail:
            raise self.fail
        self.sent.append((list(images), prompt, n, shape))
        return ModelResult(images=[png_bytes() for _ in range(n)])


def make_studio(tmp_path, *, model=None, cap=20.0, collection=True, chain=None):
    robot = load_default()
    engine = Engine(
        character=robot,
        config=Config("fake/model", 0.04, 3, cap, list(robot.references)),
        library=Library(tmp_path / "library"),
        ledger=tmp_path / "data" / "ledger.jsonl",
        model=model or Model(),
    )
    chain = chain or FakeChain()
    source = Collection(
        tmp_path / "cache", policy=FIRST_POLICY, get_json=chain.get_json, get_bytes=chain.get_bytes
    )
    return Studio(engine, collection=source if collection else None, data_dir=tmp_path / "data")


def test_an_nft_by_any_id_form_is_one_item(tmp_path):
    studio = make_studio(tmp_path)
    ids = {studio.add_nft(x) for x in (FP_23, FIRST_POLICY + NAME_23, NAME_23)}
    assert len(ids) == 1
    assert studio.library.meta(ids.pop())["fingerprint"] == FP_23
    assert studio.library.meta(studio.add_nft(random=True))["fingerprint"] in (FP_23, FP_26)


def test_bad_ids_no_collection_and_a_dead_chain_say_so(tmp_path):
    with pytest.raises(ValueError):
        make_studio(tmp_path).add_nft("Name #02690")
    with pytest.raises(NotConfigured, match="No NFT collection configured."):
        make_studio(tmp_path, collection=False).add_nft(FP_23)

    class Dead(FakeChain):
        def get_json(self, *args, **kwargs):
            raise OSError("timed out")

    with pytest.raises(ChainUnreachable, match="Couldn't reach the blockchain or IPFS: timed out"):
        make_studio(tmp_path / "x", chain=Dead()).add_nft(FP_23)


def test_a_skin_makes_one_try_and_a_meme_the_configured_tries(tmp_path):
    model = Model()
    studio = make_studio(tmp_path, model=model)
    skin = studio.make(studio.add_nft(FP_23))
    meme = studio.make(studio.add_meme(png_bytes(), "cat.png"))
    assert len(skin.tries) == 1 and len(meme.tries) == 3
    assert [shape for *_, shape in model.sent] == ["square", "auto"]


def test_memes_use_the_chosen_look_unless_given_another(tmp_path):
    model = Model()
    studio = make_studio(tmp_path, model=model)
    skin = studio.make(studio.add_upload(png_bytes(), "toy.png"))
    look = studio.choose_look(skin.tries[0])
    assert studio.look() == look
    meme = studio.add_meme(png_bytes(), "cat.png")
    studio.make(meme)
    assert model.sent[-1][0][-1] == look  # the chosen look is the meme's second image
    studio.make(meme, look=None)
    assert look not in model.sent[-1][0]  # the chat tools ask for the plain look
    assert studio.choose_look(None) is None and studio.look() is None


def test_only_a_saved_try_can_become_the_look(tmp_path):
    studio = make_studio(tmp_path)
    item = studio.add_meme(png_bytes(), "cat.png")
    with pytest.raises(NotFound, match="Pick one of your saved tries."):
        studio.choose_look(studio.library.input_path(item))
    with pytest.raises(NotFound):
        studio.choose_look(tmp_path / "elsewhere.png")


def test_errors_come_back_in_plain_words(tmp_path):
    studio = make_studio(tmp_path, model=Model(fail=RuntimeError("quota")))
    item = studio.add_nft(FP_23)
    with pytest.raises(ModelFailed, match="The image model failed: RuntimeError: quota"):
        studio.make(item)
    with pytest.raises(NotFound):
        studio.make("2026-01-01-nothing-here")
    with pytest.raises(NotFound, match="Run 1 has no try 1."):
        studio.make(item, refine=(1, 1))
    working = make_studio(tmp_path / "ok")
    done = working.add_nft(FP_23)
    working.make(done)
    with pytest.raises(ValueError, match="Say what to change"):
        working.make(done, refine=(1, 1))
    poor = make_studio(tmp_path / "poor", cap=0.01)
    with pytest.raises(CapReached):
        poor.make(poor.add_meme(png_bytes(), "cat.png"))


def test_an_approved_skin_is_locked_and_is_its_own_image(tmp_path):
    studio = make_studio(tmp_path)
    item = studio.add_nft(FP_23)
    first = studio.make(item)
    studio.make(item)
    assert studio.skin_image(item) == studio.library.tries(item, 2)[0]  # newest until approved
    studio.library.approve(item, 1, 1, tmp_path / "out")
    assert studio.approved_try(item) == studio.skin_image(item) == first.tries[0]
    with pytest.raises(Locked):
        studio.make(item)


def test_the_prompt_view_is_for_skins_and_spends_nothing(tmp_path):
    studio = make_studio(tmp_path)
    item = studio.add_nft(FP_23)
    shown = studio.prompt(item)
    assert shown["last"] is None and "robo" in shown["current"]
    studio.make(item)
    assert studio.prompt(item)["last"] == shown["current"]
    with pytest.raises(ValueError, match="SKINs only"):
        studio.prompt(studio.add_meme(png_bytes(), "cat.png"))
    assert studio.spend().spent_usd == pytest.approx(0.04)


def test_the_robot_speaks_for_itself_and_a_bare_pack_gets_a_neutral_colour(tmp_path):
    from pathlib import Path

    from fraug.character import load_character
    from fraug.surfaces.studio import NEUTRAL_ACCENT

    robot = load_character(Path(__file__).parent / "fixtures" / "characters" / "robot")
    studio = make_studio(tmp_path)
    studio.engine.character = robot
    words = studio.words()
    assert words["plain"] == "original tin robo" and words["accent"] == "#4a6fa5"
    assert [r["label"] for r in words["reasons"]] == ["Rusty", "Other"]
    assert words["quick_notes"] == [{"label": "More tin", "text": "Shinier tin, more rivets."}]
    bare = dataclasses.replace(robot, accent="")
    studio.engine.character = bare
    assert studio.words()["accent"] == NEUTRAL_ACCENT


def test_every_redo_records_the_run_it_replaces_with_its_note(tmp_path):
    model = Model()
    studio = make_studio(tmp_path, model=model)
    item = studio.add_nft(FP_23)
    rejects = lambda: studio.library.meta(item).get("rejects", [])  # noqa: E731
    studio.make(item)
    assert rejects() == []  # a first run replaces nothing
    studio.make(item, note=" less hat ")
    studio.make(item, note="no pink", refine=(1, 1))
    studio.make(item)
    studio.make(item, record=False)  # the caller recorded the ticked reasons itself
    assert rejects() == [
        {"run": 1, "reasons": [], "note": "less hat"},
        {"run": 1, "reasons": [], "note": "no pink"},
        {"run": 3, "reasons": []},
    ]
    model.fail = RuntimeError("down")
    with pytest.raises(ModelFailed):
        studio.make(item, note="never sent")
    assert len(rejects()) == 3
    model.fail = None
    meme = studio.add_meme(png_bytes(), "cat.png")
    studio.make(meme)
    studio.make(meme, note="again")
    assert "rejects" not in studio.library.meta(meme)


def test_a_changed_rule_is_used_by_the_next_run_without_a_restart(tmp_path, tmp_character):
    from fraug.character import save_collection

    root, load = tmp_character
    model = Model()
    studio = make_studio(tmp_path, model=model)
    studio = Studio.build(
        library_root=tmp_path / "library",
        ledger=tmp_path / "data" / "ledger.jsonl",
        config=studio.config,
        model=model,
        character=load(root),
    )
    loaded = studio.character
    item = studio.library.add_subject(
        Subject(
            "collection",
            png_bytes(),
            ("Laser Eyes",),
            fingerprint="asset1robot",
            unit=loaded.collection.policy + "01",
        ),
        today=date(2026, 12, 1),
    )
    studio.make(item)
    assert "Two red lamps for eyes." in model.sent[-1][1]
    assert studio.character is loaded  # unchanged files are not loaded again

    rules = dataclasses.replace(loaded.collection, traits={"Laser Eyes": "One blue lamp."})
    path = save_collection(root, rules)
    assert "One blue lamp." in studio.prompt(item)["current"]
    studio.make(item)
    assert "One blue lamp." in model.sent[-1][1] and "Two red" not in model.sent[-1][1]

    good = path.read_text()
    path.write_text(good + "\nsurprise = 1\n")
    sent, spent = len(model.sent), studio.spend().spent_usd
    with pytest.raises(ValueError, match="nothing was made"):
        studio.make(item)
    assert len(model.sent) == sent and studio.spend().spent_usd == spent
    path.write_text(good)
    studio.make(item)
    assert len(model.sent) == sent + 1
