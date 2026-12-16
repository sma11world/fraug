"""What the engine asks an image model for, and what it gets back. Providers (engine/fal.py)
implement ImageModel; tests pass a fake, so no test reaches a paid API."""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ModelResult:
    images: list[bytes]
    raw: dict = field(default_factory=dict)


# (images in order: input first, then references; prompt; how many tries; "auto" or "square")
ImageModel = Callable[[list[Path], str, int, str], ModelResult]
