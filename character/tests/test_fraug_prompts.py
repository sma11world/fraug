import functools

import fraug.engine.prompts as _prompt
from fraug.character import load_default

FRAUG = load_default()
RAT_EARS = FRAUG.collection.variants[0].options
build_prompt = functools.partial(_prompt.build_prompt, character=FRAUG)
build_mutation_prompt = functools.partial(_prompt.build_mutation_prompt, character=FRAUG)


def test_prompt_says_which_image_is_the_meme_and_which_are_fraugs():
    prompt = build_prompt(note="", reference_count=2)
    assert "Image 1" in prompt
    assert "images 2 to 3" in prompt.lower()
    assert "text" in prompt.lower()


def test_single_reference_is_named_singly():
    assert "image 2 shows" in build_prompt(note="", reference_count=1).lower()


def test_note_is_appended_verbatim():
    prompt = build_prompt(note="  make the left one tiny  ", reference_count=1)
    assert prompt.endswith("make the left one tiny")


def test_empty_note_adds_nothing():
    assert "note" not in build_prompt(note="   ", reference_count=1).lower()


def test_mutation_prompt_puts_the_fraug_first_and_the_figure_last():
    one = build_mutation_prompt(note="", reference_count=1, traits=[])
    assert one.startswith("Image 1 shows the fraug")
    assert "Image 2 is a 3D toy figure" in one
    two = build_mutation_prompt(note="more ears", reference_count=2, traits=["Rat"])
    assert two.startswith("Images 1 to 2 show the fraug")
    assert "Image 3 is a 3D toy figure" in two
    assert "traits are: Rat." in two
    assert two.endswith("more ears")


def test_chosen_fraug_prompt_makes_everyone_that_exact_fraug():
    prompt = build_prompt(note="", reference_count=1, chosen=True)
    assert "Image 2 shows the fraug" in prompt
    assert "every person or character" in prompt
    assert "exact" in prompt
    assert "species" not in prompt  # no license to vary the fraug


def test_mutation_prompt_is_frog_first():
    prompt = build_mutation_prompt(note="", reference_count=1, traits=[])
    for words in ("No rat snout", "buck teeth", "whiskers", "green clay"):
        assert words in prompt


def test_house_style_drops_tag_teeth_nose_traits_and_says_so():
    traits = ["Rat", "Silver Teeth", "Black Nose", "Macha Green Tag", "Basic Tail", "Open Eyes"]
    prompt = build_mutation_prompt(note="", reference_count=1, traits=traits)
    assert "traits are: Rat, Basic Tail, Open Eyes." in prompt
    for banned in ("Silver Teeth", "Black Nose", "Green Tag"):
        assert banned not in prompt
    for rule in ("no tag", "no teeth of any kind", "no whiskers", "slim"):
        assert rule in prompt


def test_playbook_rules_go_in_and_banned_traits_stay_out():
    traits = ["Rat", "Snorkel", "Clown Head", "Yellow Tag", "Black Nose", "Gold Teeth", "Big Ears"]
    prompt = build_mutation_prompt(note="", reference_count=1, traits=traits)
    assert "solid black lenses" in prompt and "no clown nose" in prompt
    assert "traits are: Rat, Snorkel, Clown Head." in prompt
    for rule in ("any ears", "any nose", "any teeth", "any whiskers", "any tag"):
        assert rule in prompt
    plain = build_mutation_prompt(note="", reference_count=1, traits=["Rat"])
    assert "snorkel" not in plain.lower()


def test_dropped_traits_match_whole_words_only():
    kept_traits = FRAUG.collection.kept_traits
    traits = [
        "Bear Head",
        "Heart Eyes",
        "Tear",
        "Pixel Hearts",
        "Earring",
        "Yellow Tag",
        "Gold Teeth",
        "Pink Nose",
        "Snorkel",
    ]
    assert kept_traits(traits) == ["Bear Head", "Heart Eyes", "Tear", "Pixel Hearts", "Snorkel"]


def test_rat_ears_vary_per_nft_but_stay_the_same_for_one_nft():
    def ears(seed):
        prompt = build_mutation_prompt(note="", reference_count=1, traits=["Rat"], seed=seed)
        return [i for i, text in enumerate(RAT_EARS) if text in prompt]

    picks = [ears(f"asset1seed{n}") for n in range(30)]
    assert all(len(p) == 1 for p in picks)  # exactly one ear look per NFT
    assert {p[0] for p in picks} == {0, 1, 2}  # all three looks show up across NFTs
    assert ears("asset1seed7") == ears("asset1seed7")  # a redo keeps its look
    no_rat = build_mutation_prompt(note="", reference_count=1, traits=["Kong"], seed="x")
    assert not any(text in no_rat for text in RAT_EARS)


def test_plain_color_heads_recolor_the_whole_fraug():
    assert "spikes" in FRAUG.collection.traits["White Head"]  # its own rule, with the crest
    rules = " ".join(FRAUG.collection.trait_rules(["Rat", "Black Body", "Mango Head"]))
    assert "whole skin" in rules and "mango orange" in rules and "that color wins" in rules
    assert "SKIN_COLOR_HEADS" not in rules  # no code names in the prompt


def test_a_figure_from_outside_the_collection_is_described_by_the_engine():
    nft = build_mutation_prompt(note="", reference_count=1, traits=[], source="nft")
    upload = build_mutation_prompt(note="", reference_count=1, traits=[], source="upload")
    assert "Image 2 is a character from an NFT collection" in nft
    assert "a drawing or a photo" in upload
