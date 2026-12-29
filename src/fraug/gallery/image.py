"""The published picture: a square WebP made from an approved PNG."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

SIZE = 1024
QUALITY = 88


def to_webp(source: bytes | Path, out: Path) -> Path:
    """Write a square SIZE x SIZE WebP of `source` to `out` (atomically)."""
    data = source.read_bytes() if isinstance(source, Path) else source
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGB")
        if im.size != (SIZE, SIZE):
            im = im.resize((SIZE, SIZE), Image.LANCZOS)
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        im.save(tmp, format="WEBP", quality=QUALITY, method=6)
    tmp.replace(out)
    return out
