"""The real image model on fal: the only code in the project that spends money.

Tests never reach the network; they pass a fake ImageModel to the engine, and only the pure
argument builders and response parsing below are tested.
"""

import os
from collections.abc import Callable
from pathlib import Path

import httpx
from dotenv import load_dotenv
from PIL import Image

from fraug.engine.model import ImageModel, ModelResult

DEFAULT_TIMEOUT_S = 300

# (prompt, uploaded image urls, number of tries, input size in px, "auto"|"square") -> arguments
BuildArgs = Callable[[str, list[str], int, tuple[int, int], str], dict]
SQUARE = {"width": 1024, "height": 1024}
# About 1 MP in each shape, edges multiples of 16 (GPT Image needs 655,360..8,294,400 px).
SIZES = {
    "square": SQUARE,
    "1:1": SQUARE,
    "9:16": {"width": 768, "height": 1360},
    "16:9": {"width": 1360, "height": 768},
    # ~2.4 MP master plates (priced ~2.4x a normal image)
    "9:16-hd": {"width": 1152, "height": 2048},
    "16:9-hd": {"width": 2048, "height": 1152},
}


def sized(shape: str) -> dict | None:
    """Fixed output size for a shape, or None for "auto" (follow the input image)."""
    return dict(SIZES[shape]) if shape in SIZES else None


def generic_args(prompt: str, urls: list[str], n: int, size: tuple[int, int], shape: str) -> dict:
    return {"prompt": prompt, "image_urls": urls, "num_images": n}


def nano_banana_args(
    prompt: str, urls: list[str], n: int, size: tuple[int, int], shape: str
) -> dict:
    return {
        "prompt": prompt,
        "image_urls": urls,
        "num_images": n,
        "resolution": "1K",
        "aspect_ratio": {"square": "1:1"}.get(
            shape, shape.removesuffix("-hd") if shape in SIZES else "auto"
        ),
        "output_format": "png",
    }


def gpt_image_args(prompt: str, urls: list[str], n: int, size: tuple[int, int], shape: str) -> dict:
    return {
        "prompt": prompt,
        "image_urls": urls,
        "num_images": n,
        "quality": "high",
        "image_size": sized(shape) or "auto",
        "output_format": "png",
    }


def flux2_size(size: tuple[int, int], target_px: int = 1024 * 1024) -> dict:
    """About 1 MP in the meme's shape, each edge a multiple of 16 within 512..2048."""
    width, height = size
    scale = (target_px / (width * height)) ** 0.5

    def edge(v: float) -> int:
        return max(512, min(2048, int(round(v * scale / 16)) * 16))

    return {"width": edge(width), "height": edge(height)}


def flux2_args(prompt: str, urls: list[str], n: int, size: tuple[int, int], shape: str) -> dict:
    return {
        "prompt": prompt,
        "image_urls": urls,
        "num_images": n,
        "image_size": sized(shape) or flux2_size(size),
        "output_format": "png",
    }


ARGUMENT_BUILDERS: dict[str, BuildArgs] = {
    "google/nano-banana-2.1/edit": nano_banana_args,
    "openai/gpt-image-2.5/flare/edit": gpt_image_args,
    "fal-ai/flux-2/edit": flux2_args,
}


MAX_INPUT_PX = 1024


def _small(path: Path) -> Path:
    """Inputs are billed by size; send at most 1024 px on the long side."""
    with Image.open(path) as image:
        if max(image.size) <= MAX_INPUT_PX:
            return path
        image = image.convert("RGB")
        image.thumbnail((MAX_INPUT_PX, MAX_INPUT_PX))
        import tempfile

        out = Path(tempfile.mkstemp(suffix=".png")[1])
        image.save(out)
        return out


def image_urls_from(response: dict) -> list[str]:
    return [image["url"] for image in response.get("images", [])]


def make_fal_model(
    model_id: str, *, timeout_s: float = DEFAULT_TIMEOUT_S, extra_args: dict | None = None
) -> ImageModel:
    """extra_args override the request arguments, e.g. {"quality": "medium"} for GPT Image."""
    load_dotenv()
    if not os.environ.get("FAL_KEY"):
        raise RuntimeError("FAL_KEY is missing; put it in .env.")

    import fal_client  # imported here so the rest of the package loads without it configured

    build_args = ARGUMENT_BUILDERS.get(model_id, generic_args)

    def call(images: list[Path], prompt: str, num_images: int, shape: str = "auto") -> ModelResult:
        with Image.open(images[0]) as meme:
            size = meme.size
        urls = [fal_client.upload_file(_small(path)) for path in images]
        response = fal_client.subscribe(
            model_id,
            arguments={**build_args(prompt, urls, num_images, size, shape), **(extra_args or {})},
            client_timeout=timeout_s,
        )
        with httpx.Client(timeout=60) as client:
            downloads = [client.get(url) for url in image_urls_from(response)]
        for download in downloads:
            download.raise_for_status()
        return ModelResult(images=[d.content for d in downloads], raw=response)

    return call
