"""The shared model config (config.json), your own cap, and the character's references."""

import json
from dataclasses import dataclass
from pathlib import Path

from fraug.character import Character


@dataclass(frozen=True)
class Config:
    model: str
    price_per_image_usd: float
    tries_per_run: int
    monthly_cap_usd: float
    references: list[Path]
    quality: str | None = None  # GPT Image quality ("medium" is ~1/3 the price of "high")

    @classmethod
    def load(cls, path: Path, *, cap_usd: float, character: Character) -> "Config":
        """The shared model config, your own cap (from local settings) and the character's
        references, or your own pictures of it if you put some in character/refs/mine/."""
        data = json.loads(Path(path).read_text())
        return cls(
            model=data["model"],
            price_per_image_usd=float(data["price_per_image_usd"]),
            tries_per_run=int(data["tries_per_run"]),
            monthly_cap_usd=float(cap_usd),
            references=own_references(character.root) or list(character.references),
            quality=data.get("quality"),
        )


def own_references(root: Path) -> list[Path]:
    """Your own pictures of the character in <root>/refs/mine/ (gitignored); they replace the
    shared references. root is the character folder."""
    folder = Path(root) / "refs" / "mine"
    if not folder.is_dir():
        return []
    images = (p for p in folder.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
    return sorted(images)[:4]
