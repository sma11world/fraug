"""Export the fraug-skin skill repo from this project, so its rules are the generator's own.

    python -m fraug.skill_export DEST [--project OWNER/REPO] [--skill OWNER/REPO]

Writes SKILL.md, README.md, references/{lingo,rules,reviewing,playbook}.md,
assets/fraug-original.png and assets/examples/ into DEST. Files there that this doesn't
write (.git, LICENSE, ...) are left alone. Free, offline.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from fraug.playbook import DROPPED_TRAIT_WORDS, GENERAL, REASONS, TRAITS
from fraug.prompt import build_mutation_prompt

ROOT = Path(__file__).resolve().parents[2]


PLAYBOOK_NOTE = (
    "> **History, not the rules.** This is how the house style was learned, version by version;\n"
    "> some early rules were later replaced. The rules in force are in `rules.md`.\n\n"
)


def rules_markdown() -> str:
    example = build_mutation_prompt(note="", reference_count=1, traits=["<the figure's traits>"])
    lines = [
        "# House-style rules",
        "",
        "Generated from `src/fraug/playbook.py` and `src/fraug/prompt.py` in the project repo.",
        "Edit those, not this file.",
        "",
        "## Every SKIN",
        "",
        GENERAL,
        "",
        "Traits whose name contains any of these words are never drawn or listed: "
        + ", ".join(f"`{w}`" for w in DROPPED_TRAIT_WORDS)
        + ".",
        "",
        "## Per trait",
        "",
        "| Trait | Rule |",
        "|---|---|",
        *(f"| {trait} | {rule} |" for trait, rule in TRAITS.items()),
        "",
        "## Reason chips (added to a redo)",
        "",
        "| Chip | Fix sent with the redo |",
        "|---|---|",
        *(f"| {key} | {fix or '(the note you type)'} |" for key, fix in REASONS.items()),
        "",
        "## The full SKIN prompt",
        "",
        "Image 1 is the fraug reference (`assets/fraug-original.png`), image 2 the NFT.",
        "",
        "```text",
        example,
        "```",
        "",
    ]
    return "\n".join(lines)


def export(dest: Path, *, project: str, skill: str, root: Path = ROOT) -> list[Path]:
    dest = Path(dest)
    source = root / "skill"

    def fill(text: str) -> str:
        return (
            text.replace("{project_url}", f"https://github.com/{project}.git")
            .replace("{skill_url}", f"https://github.com/{skill}.git")
            .replace("{project}", f"[{project}](https://github.com/{project})")
            .replace("{skill}", f"[{skill}](https://github.com/{skill})")
        )

    files = {
        "SKILL.md": fill((source / "SKILL.md").read_text()),
        "README.md": fill((source / "README.md").read_text()),
        "references/lingo.md": (source / "references" / "lingo.md").read_text(),
        "references/reviewing.md": (source / "references" / "reviewing.md").read_text(),
        "references/rules.md": rules_markdown(),
        "references/playbook.md": PLAYBOOK_NOTE + (root / "playbook" / "skins.md").read_text(),
    }
    written = []
    for name, text in files.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        written.append(path)
    art = dest / "assets" / "fraug-original.png"
    art.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / "refs" / "fraug-original.png", art)
    written.append(art)
    examples = dest / "assets" / "examples"
    if examples.is_dir():  # replaced as a whole, so a removed pair disappears too
        shutil.rmtree(examples)
    shutil.copytree(source / "assets" / "examples", examples)
    written.extend(sorted(examples.iterdir()))
    return written


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dest", type=Path)
    parser.add_argument("--project", default="sma11world/fraug")
    parser.add_argument("--skill", default="sma11world/fraug-skin")
    args = parser.parse_args()
    for path in export(args.dest, project=args.project, skill=args.skill):
        print(path)


if __name__ == "__main__":
    main()
