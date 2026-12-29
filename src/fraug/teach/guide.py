"""The trait guide: what a good SKIN of each trait looks like, in words and starred references.

For people (and Claude) judging and writing rules; none of it is sent to the image model.
It lives in character/collections/<slug>/trait-guide.json. References are fingerprints, so they
show on any machine: from the library, or from the committed gallery.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fraug.character import CharacterError, check_guide
from fraug.engine import Library
from fraug.gallery import Gallery

EMPTY = {"category": "", "good": "", "bad": "", "refs": [], "by": ""}


def guide_file(root: Path, slug: str) -> Path:
    return Path(root) / "collections" / slug / "trait-guide.json"


def load(path: Path) -> dict[str, dict]:
    """trait -> {category, good, bad, refs, by}, in the file's order; {} without a file."""
    if not path.is_file():
        return {}
    traits = json.loads(path.read_text())["traits"]
    return {trait: {**EMPTY, **entry} for trait, entry in traits.items()}


def save(path: Path, traits: dict[str, dict]) -> None:
    """Validate, then write atomically."""
    data = {"traits": traits}
    problems = check_guide(data, path.name)
    if problems:
        raise CharacterError(problems)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def toggle_reference(path: Path, trait: str, fingerprint: str | None) -> list[str]:
    """Star or unstar one reference for a trait (None clears them). The first star a person
    gives replaces the references Claude suggested."""
    traits = load(path)
    entry = traits.setdefault(trait, {**EMPTY, "refs": []})
    refs = entry["refs"] if entry["by"] == "owner" else []
    if fingerprint is None:
        refs = []
    elif fingerprint in refs:
        refs = [r for r in refs if r != fingerprint]
    else:
        refs = [*refs, fingerprint]
    entry["refs"], entry["by"] = refs, "owner"
    save(path, traits)
    return refs


def approved_pictures(library: Library) -> dict[str, Path]:
    """fingerprint -> the approved try, for the SKINs in this library."""
    out = {}
    for item in library.list_memes():
        meta = library.meta(item)
        pick = meta.get("approved")
        if pick and meta.get("fingerprint"):
            path = library.run_dir(item, pick["run"]) / f"try-{pick['try']}.png"
            if path.is_file():
                out[meta["fingerprint"]] = path
    return out


def reference_picture(fingerprint: str, local: dict[str, Path], gallery: Gallery) -> Path | None:
    """The reference's full-size try if it was made here, else its shared gallery copy."""
    return local.get(fingerprint) or gallery.picture(fingerprint)
