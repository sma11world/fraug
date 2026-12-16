"""Teaching: the evidence, the guide, rules and proposals. Robot character, fake model."""

import time
from dataclasses import replace
from datetime import date

import pytest
from conftest import png_bytes

from fraug.character import save_collection
from fraug.engine import Config, ModelResult
from fraug.gallery import Gallery
from fraug.sources import Subject
from fraug.surfaces.studio import Studio
from fraug.teach import RuleChanged, Teach
from fraug.teach.evidence import records

OTHER = "cd" * 28


class Model:
    def __init__(self):
        self.prompts, self.fail = [], None

    def __call__(self, images, prompt, n, shape="auto"):
        if self.fail:
            raise self.fail
        self.prompts.append(prompt)
        return ModelResult(images=[png_bytes() for _ in range(n)])


class Shop:
    """A library of reviewed SKINs, made through Studio as the page makes them."""

    def __init__(self, tmp_path, tmp_character):
        self.root, load = tmp_character
        robot = load(self.root)
        self.model, self.out, self.made = Model(), tmp_path / "out", 0
        self.studio = Studio.build(
            library_root=tmp_path / "library",
            ledger=tmp_path / "data" / "ledger.jsonl",
            config=Config("fake/model", 0.04, 3, 20.0, list(robot.references)),
            model=self.model,
            character=robot,
        )
        self.library = self.studio.library

    @property
    def character(self):
        return self.studio.character

    def second(self, policy=OTHER, **rules):
        """Add a second collection to the pack."""
        first = self.character.collection
        both = replace(first, slug=policy[:8], policy=policy, traits={}, variants=(), **rules)
        save_collection(self.root, both)
        self.studio.refresh()

    def teach(self, trait, rule, slug=None):
        rules = self.character.collections[slug or self.character.default_collection]
        save_collection(self.root, replace(rules, traits={**rules.traits, trait: rule}))
        self.studio.refresh()

    def skin(self, *traits, policy=None, make=True):
        self.made += 1
        policy = policy or self.character.collection.policy
        subject = Subject(
            "collection",
            png_bytes(),
            traits,
            fingerprint=f"asset1fake{self.made:04d}",
            unit=f"{policy}{self.made:04d}",
        )
        item = self.library.add_subject(subject, today=date(2026, 12, 1))
        if make:
            self.studio.make(item)
        return item

    def approve(self, item, run=None):
        self.library.approve(item, run or self.library.runs(item)[-1], 1, self.out)
        return item

    def reject(self, item, reasons=()):
        self.library.record_reject(item, list(reasons))
        return item

    def record(self, trait, slug=None):
        slug = slug or self.character.default_collection
        found = {r.trait: r for r in records(self.library, self.character, slug)}
        return found[trait]


@pytest.fixture
def shop(tmp_path, tmp_character):
    return Shop(tmp_path, tmp_character)


# === the evidence ===


def test_each_nft_counts_once_by_its_first_run(shop):
    item = shop.skin("Claw")
    shop.studio.make(item, note="smaller claw")
    shop.approve(item)
    shop.library.set_aside(shop.skin("Claw"), True)
    shop.approve(shop.skin("Claw"))
    shop.skin("Claw")
    record = shop.record("Claw")
    assert (record.judged, record.failed, record.waiting) == (3, 2, 1)
    assert record.notes == ("smaller claw",)
    assert len(record.rejected) == 2 and len(record.approved) == 2
    assert all(p.is_file() for p in record.rejected + record.approved)


def test_a_changed_rule_restarts_only_its_own_traits_record(shop):
    shop.teach("Claw", "One big claw. Painted red.")
    for _ in range(2):
        shop.reject(shop.skin("Claw", "Wheels"))
    assert (shop.record("Claw").failed, shop.record("Wheels").failed) == (2, 2)
    shop.teach("Claw", "One big claw.")  # shorter: still inside the old prompts
    assert (shop.record("Claw").judged, shop.record("Wheels").judged) == (0, 2)
    shop.approve(shop.skin("Claw"))
    assert (shop.record("Claw").judged, shop.record("Claw").failed) == (1, 0)


def test_runs_from_before_rules_were_saved_are_read_from_their_prompt(shop):
    shop.teach("Claw", "One big claw.")
    with_rule, without = shop.reject(shop.skin("Claw")), shop.reject(shop.skin("Claw"))
    for item in (with_rule, without):
        (shop.library.run_dir(item, 1) / "rules.json").unlink()
    (shop.library.run_dir(without, 1) / "prompt.txt").write_text("an older prompt")
    assert shop.record("Claw").judged == 1


def test_a_note_typed_before_notes_were_recorded_is_still_found(shop):
    item = shop.skin("Claw")
    shop.studio.make(item, note="smaller claw", record=False)
    shop.studio.make(item, note="no shine", refine=(2, 1), record=False)
    record = shop.record("Claw")
    assert record.failed == 1 and record.notes == ("no shine", "smaller claw")


def test_edited_prompts_and_refines_say_nothing_about_a_rule(shop):
    item = shop.skin("Claw", make=False)
    shop.studio.make(item, prompt="my own words")
    shop.reject(item)
    assert shop.record("Claw").judged == 0


def test_a_restarted_skin_still_counts_as_failed(shop):
    item = shop.skin("Claw")
    shop.studio.make(item)
    shop.library.archive_runs(item, keep=[2])
    shop.approve(item)
    record = shop.record("Claw")
    assert (record.judged, record.failed) == (1, 1)
    assert "runs-archive" in str(record.rejected[0]) and record.rejected[0].is_file()


def test_the_limits_for_a_candidate(shop):
    for _ in range(4):
        shop.reject(shop.skin("Claw"), ["rust"])
    for _ in range(20):
        shop.approve(shop.skin("Wheels"))
    assert not shop.record("Claw").candidate  # 4 judged
    shop.reject(shop.skin("Claw"), ["rust"])
    claw = shop.record("Claw")
    assert claw.candidate and claw.reasons == (("rust", 5),)
    assert records(shop.library, shop.character, shop.character.default_collection)[0] == claw
    base = replace(claw, judged=10, failed=2, collection_rate=0.1)
    assert base.candidate and not replace(base, failed=1).candidate  # 20%
    assert not replace(base, collection_rate=0.14).candidate  # 1.5 times the collection


def test_a_trait_that_only_sits_beside_the_bad_one_is_no_candidate(shop):
    for _ in range(5):
        shop.reject(shop.skin("Claw", "Blue Wall"))
    for _ in range(20):
        shop.approve(shop.skin("Blue Wall"))
    assert shop.record("Claw").candidate and not shop.record("Blue Wall").candidate


def test_collections_other_nfts_uploads_and_claude_never_mix(shop):
    from fraug.teach import prescreen

    shop.second()
    shop.reject(shop.skin("Claw"))
    shop.approve(shop.skin("Claw", policy=OTHER))
    shop.reject(shop.skin("Claw", policy="ef" * 28))  # not one of the character's collections
    upload = shop.studio.add_upload(png_bytes(), "toy.png")
    shop.studio.make(upload)
    shop.reject(upload)
    looked = shop.skin("Claw")
    prescreen.record(shop.library, looked, run=1, try_number=1, verdict="redo", reasons=["other"])
    first, second = shop.record("Claw"), shop.record("Claw", OTHER[:8])
    # record() knows fraug's chips; "other" is in both packs
    assert (first.judged, first.failed, first.waiting, first.reasons) == (1, 1, 1, ())
    assert (second.judged, second.failed, second.collection_rate) == (1, 0, 0.0)


def test_dropped_traits_are_not_listed(shop):
    shop.reject(shop.skin("Ear Tag", "Claw"))
    slug = shop.character.default_collection
    assert "Ear Tag" not in {r.trait for r in records(shop.library, shop.character, slug)}


def test_thousands_of_items_stay_quick(shop, tmp_path):
    import json

    shop.teach("Claw", "One big claw.")
    unit = shop.character.collection.policy
    for n in range(3000):
        item = shop.library.root / f"2026-12-01-asset1many{n:04d}"
        (item / "runs" / "001").mkdir(parents=True)
        (item / "input.png").write_bytes(b"")
        meta = {"kind": "skin", "fingerprint": item.name[11:], "unit": f"{unit}{n:04d}"}
        (item / "item.json").write_text(json.dumps({**meta, "traits": ["Claw", "Wheels", "Hat"]}))
        (item / "runs" / "001" / "note.txt").write_text("")
        (item / "runs" / "001" / "prompt.txt").write_text("One big claw." * 100)
    started = time.perf_counter()
    assert shop.record("Claw").waiting == 3000
    took = time.perf_counter() - started
    print(f"3000 items: {took:.2f}s")
    assert took < 10  # generous for a busy machine; about a second in practice


# === the guide ===


def test_starring_references(tmp_path):
    from fraug.teach import guide

    path = tmp_path / "trait-guide.json"
    assert guide.load(path) == {}
    assert guide.toggle_reference(path, "Claw", "asset1a") == ["asset1a"]
    assert guide.toggle_reference(path, "Claw", "asset1b") == ["asset1a", "asset1b"]
    assert guide.toggle_reference(path, "Claw", "asset1a") == ["asset1b"]
    assert guide.load(path)["Claw"]["by"] == "owner"
    assert guide.toggle_reference(path, "Claw", None) == []
    with pytest.raises(ValueError, match="fingerprint"):
        guide.toggle_reference(path, "Claw", "../../etc/passwd")
    assert guide.load(path)["Claw"]["refs"] == []


def test_a_reference_shows_from_the_library_or_else_the_gallery(shop, tmp_path):
    from fraug.teach import guide

    item = shop.approve(shop.skin("Claw"))
    here = shop.library.meta(item)["fingerprint"]
    gallery = Gallery(tmp_path)
    gallery.pictures.mkdir()
    (gallery.pictures / "asset1shared.webp").write_bytes(b"webp")
    local = guide.approved_pictures(shop.library)
    assert guide.reference_picture(here, local, gallery) == shop.library.run_dir(item, 1) / (
        "try-1.png"
    )
    assert guide.reference_picture("asset1shared", local, gallery).name == "asset1shared.webp"
    assert guide.reference_picture("asset1gone", local, gallery) is None


@pytest.mark.parametrize(
    "text, problem",
    [
        ("{", "not valid JSON"),
        ("[]", "must be a table of traits"),
        ('{"traits": {"Claw": {"refs": ["2026-01-01-x"]}}}', "isn't an asset1… fingerprint"),
        ('{"traits": {"Claw": {"goood": "x"}}}', "traits.Claw.goood: unknown key"),
        ('{"traits": {}, "policy": "x"}', "policy: unknown key"),
    ],
)
def test_the_checker_names_what_is_wrong_in_a_guide(tmp_character, text, problem):
    from fraug.character import check_character
    from fraug.teach import guide

    root, _ = tmp_character
    assert check_character(root) == []  # a collection needs no guide
    path = guide.guide_file(root, "abcdef01")
    path.write_text(text)
    [found] = check_character(root)
    assert found.startswith("collections/abcdef01/trait-guide.json") and problem in found


# === rules and proposals ===


@pytest.fixture
def teach(shop):
    for _ in range(5):
        shop.reject(shop.skin("Claw"), ["rust"])
    for _ in range(5):
        shop.approve(shop.skin("Wheels"))
    return Teach(shop.studio)


def toml(shop):
    return (shop.root / "collections" / "abcdef01" / "collection.toml").read_text()


def test_save_replace_and_remove_touch_one_line(shop, teach):
    save_collection(shop.root, shop.character.collection)  # the tool's layout first
    plain = toml(shop).splitlines()
    record = teach.save_rule("Claw", "  One big claw,\n  painted red. ", expected="")
    assert record.rule == "One big claw, painted red." and record.judged == 0
    added = toml(shop).splitlines()
    assert [x for x in added if x not in plain] == ['Claw = "One big claw, painted red."']
    assert [x for x in plain if x not in added] == []
    teach.save_rule("Claw", "Two claws.", expected="One big claw, painted red.")
    assert 'Claw = "Two claws."' in toml(shop) and "painted" not in toml(shop)
    gone = teach.save_rule("Claw", "", expected="Two claws.")
    assert gone.rule == "" and toml(shop).splitlines() == plain


def test_a_rule_that_changed_meanwhile_is_not_overwritten(shop, teach):
    save_collection(
        shop.root, replace(shop.character.collection, traits={"Claw": "Someone else's."})
    )
    before = toml(shop)
    with pytest.raises(RuleChanged, match="Reload"):
        teach.save_rule("Claw", "Mine.", expected="")
    assert toml(shop) == before


def test_rules_that_cannot_work_are_refused(shop, teach):
    before = toml(shop)
    shop.skin("Ear Tag")
    for trait, text, message in [
        ("Ear Tag", "Draw it.", "has the trait|never drawn"),
        ("Clwa", "Typo.", "No SKIN, rule"),
        ("Claw", "x" * 2001, "over 2,000"),
    ]:
        for act in (
            lambda t=trait, x=text: teach.save_rule(t, x, expected=""),
            lambda t=trait, x=text: teach.propose(t, x, ""),
        ):
            with pytest.raises(ValueError, match=message):
                act()
    with pytest.raises(ValueError, match="never drawn"):
        teach.preview("Ear Tag", "Draw it.")
    with pytest.raises(ValueError, match="needs the rule"):
        teach.propose("Claw", "  ", "")
    assert toml(shop) == before and teach.proposals() == {}


def test_the_preview_is_what_gets_sent_after_saving(shop, teach):
    before = toml(shop)
    shown = teach.preview("Claw", "One big claw.")
    assert "One big claw." in shown and toml(shop) == before
    teach.save_rule("Claw", "One big claw.", expected="")
    newest = sorted(
        i for i in shop.library.list_memes() if "Claw" in shop.library.meta(i)["traits"]
    )[-1]
    shop.studio.make(newest)
    assert shop.model.prompts[-1] == shown
    assert "Never made." in teach.preview("Antenna", "Never made.")  # no SKIN has it yet


def test_a_proposal_waits_for_a_person_and_goes_once_a_rule_is_saved(shop, teach):
    before = toml(shop)
    teach.propose("Claw", "One big claw.", "5 of 5 drew two")
    again = Teach(shop.studio).proposals()["Claw"]
    assert (again.text, again.why) == ("One big claw.", "5 of 5 drew two")
    assert toml(shop) == before and teach.record("Claw").rule == ""
    assert teach.proposals_file.relative_to(shop.studio.data_dir).parts == (
        "teach",
        "abcdef01",
        "proposals.json",
    )
    teach.save_rule("Claw", "One claw.", expected="")
    assert teach.proposals() == {}


def test_a_trait_only_in_the_guide_can_be_taught_too(shop, teach):
    from fraug.teach import guide

    guide.save(teach.guide_file, {"Gold Head": {"good": "All gold.", "refs": []}})
    assert teach.record("Gold Head").judged == 0
    assert teach.save_rule("Gold Head", "Gold tin.", expected="").rule == "Gold tin."


def test_only_approved_skins_with_the_trait_can_be_starred(shop, teach):
    good = shop.approve(shop.skin("Claw"))
    fingerprint = shop.library.meta(good)["fingerprint"]
    assert teach.toggle_reference("Claw", fingerprint) == [fingerprint]
    assert list(teach.reference_pictures("Claw")) == [fingerprint]
    for wrong in ("asset1fake0001", "asset1fake0006", "asset1nowhere"):  # rejected, other, none
        with pytest.raises(ValueError, match="approved SKIN with that trait"):
            teach.toggle_reference("Claw", wrong)
    assert teach.toggle_reference("Claw", fingerprint) == []


# === fraug teach ===


@pytest.fixture
def repo(shop, teach, tmp_path):
    """tmp_path as a repo: character/, config.json, library/ and data/, with no settings."""
    import json

    config = {"model": "fake/model", "price_per_image_usd": 0.04, "tries_per_run": 3}
    (tmp_path / "config.json").write_text(json.dumps(config))
    return tmp_path


def test_the_command_line_reads_and_proposes(repo, shop, capsys):
    import json

    from fraug.teach.__main__ import main

    before = toml(shop)
    assert main(["list"], root=repo) == 0
    [found] = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert found["trait"] == "Claw" and found["needs_rule"] and found["reasons"] == {"rust": 5}
    main(["list", "--all"], root=repo)
    assert len(capsys.readouterr().out.splitlines()) == 3  # Laser Eyes has a rule, no SKIN
    assert main(["propose", "Claw", "--text", "One claw.", "--why", "saw two"], root=repo) == 0
    capsys.readouterr()
    main(["show", "Claw"], root=repo)
    shown = json.loads(capsys.readouterr().out)
    assert shown["proposal"] == {"text": "One claw.", "why": "saw two"} and shown["rule"] == ""
    assert len(shown["rejected"]) == 5
    assert main(["show", "Clwa"], root=repo) == 1
    assert "No SKIN, rule" in capsys.readouterr().err
    assert main(["report"], root=repo) == 0
    assert "**Claw**" in (repo / "playbook" / "report.md").read_text()
    assert toml(shop) == before


def test_no_command_saves_a_rule():
    import re
    from pathlib import Path

    import fraug.teach.__main__ as cli

    text = Path(cli.__file__).read_text()
    assert re.findall(r'add_parser\("(\w+)"', text) == ["list", "show", "propose", "report"]
    assert "save_rule" not in text and "toggle_reference" not in text
