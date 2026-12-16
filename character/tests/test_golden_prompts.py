"""V1's prompts, byte for byte (spec/SPEC-pack-format.md).

golden/prompts.json was recorded from V1 code before fraug's data moved into character/.
Moving data must never change what the model is sent. Re-record only after the owner approves
a wording change:

    .venv/bin/python character/tests/test_golden_prompts.py --record

The recorded file is the source of the cases, so the test itself needs no case list.
When the prompt builders' signatures change, update render() and nothing else.
"""

import hashlib
import json
import sys
from pathlib import Path

from fraug.character import load_default
from fraug.engine.prompts import build_mutation_prompt, build_prompt, build_refine_prompt

GOLDEN = Path(__file__).parent / "golden" / "prompts.json"


def _seed_for_variant(index: int, variants: int) -> str:
    """A seed whose stable hash picks Rat ear variant `index`."""
    n = 0
    while True:
        seed = f"asset1golden{n}"
        if int(hashlib.sha256(seed.encode()).hexdigest(), 16) % variants == index:
            return seed
        n += 1


def cases() -> list[dict]:
    """The inputs to record. Used only by --record (first run: from V1 code)."""
    rules = load_default().collection
    TRAITS, RAT_EARS = rules.traits, rules.variants[0].options

    pfp = {"kind": "pfp", "note": "", "refs": 1, "source": "collection", "seed": "asset1golden"}
    out = [{**pfp, "traits": [trait]} for trait in TRAITS]
    out += [
        {**pfp, "traits": []},
        {**pfp, "traits": ["Ear Tag", "Earring", "Gold Teeth", "Whiskers", "Snorkel"]},
        {**pfp, "traits": ["Rat", "Black Body", "White Head", "Angry Eyes", "Cheese Head"]},
        {**pfp, "traits": ["Snorkel"], "refs": 3},
        {**pfp, "traits": ["Kong"], "note": "  more frog  "},
        {**pfp, "traits": ["Snorkel", "Rat"], "source": "nft"},
        {**pfp, "traits": ["Snorkel", "Rat"], "source": "upload"},
        {**pfp, "traits": ["Rat"], "seed": ""},
    ]
    out += [
        {**pfp, "traits": ["Rat"], "seed": _seed_for_variant(i, len(RAT_EARS))}
        for i in range(len(RAT_EARS))
    ]
    meme = {"kind": "meme", "note": "", "refs": 1, "chosen": False}
    out += [
        meme,
        {**meme, "refs": 3},
        {**meme, "note": "make the left one tiny"},
        {**meme, "chosen": True},
        {**meme, "chosen": True, "note": "all of them waving"},
        {"kind": "refine", "note": "  brighter background  "},
    ]
    return out


def render(case: dict) -> str:
    if case["kind"] == "pfp":
        return build_mutation_prompt(
            character=load_default(),
            note=case["note"],
            reference_count=case["refs"],
            traits=case["traits"],
            source=case["source"],
            seed=case["seed"],
        )
    if case["kind"] == "meme":
        return build_prompt(
            character=load_default(),
            note=case["note"],
            reference_count=case["refs"],
            chosen=case["chosen"],
        )
    return build_refine_prompt(character=load_default(), note=case["note"])


def test_every_prompt_is_byte_identical_to_v1():
    recorded = json.loads(GOLDEN.read_text())
    assert len(recorded) == 50, "cases were dropped from the golden file"
    for entry in recorded:
        assert render(entry["case"]) == entry["prompt"], entry["case"]


if __name__ == "__main__" and sys.argv[1:] == ["--record"]:
    GOLDEN.parent.mkdir(exist_ok=True)
    RAT_EARS = load_default().collection.variants[0].options
    data = [{"case": case, "prompt": render(case)} for case in cases()]
    rat = {d["prompt"] for d in data if d["case"].get("traits") == ["Rat"]}
    assert all(any(v in p for p in rat) for v in RAT_EARS), "a Rat variant is not covered"
    GOLDEN.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    print(f"recorded {len(data)} prompts to {GOLDEN}")
