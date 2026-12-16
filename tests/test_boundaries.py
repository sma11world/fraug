"""The surfaces use the engine only through its package, every paid image goes through
Engine.run, and the page is HTTP only: it reaches the rest through Studio and Desk."""

import ast
from datetime import datetime
from pathlib import Path

import pytest
from conftest import png_bytes

SRC = Path(__file__).resolve().parents[1] / "src" / "fraug"
SURFACES = [
    "surfaces/studio.py",
    "surfaces/desk.py",
    "surfaces/app.py",
    "surfaces/page.py",
    "surfaces/mcp.py",
    "surfaces/batch.py",
    "surfaces/bakeoff.py",
]


TEACH = [f"teach/{path.name}" for path in sorted((SRC / "teach").glob("*.py"))]


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
    return found


@pytest.mark.parametrize("surface", SURFACES + TEACH)
def test_surfaces_use_the_engine_package_only(surface):
    modules = imported_modules(SRC / surface)
    inner = sorted(m for m in modules if m.startswith("fraug.engine."))
    assert inner == [], f"{surface} reaches inside the engine: {inner}"


def test_the_page_is_http_only():
    """Routing, the host and X-Fraug checks, static files and the STATUS table; every action is
    App's, and each of its errors has one status."""
    fraug = sorted(m for m in imported_modules(SRC / "surfaces/page.py") if m.startswith("fraug"))
    assert fraug == [
        "fraug.gallery",
        "fraug.surfaces.app",
        "fraug.surfaces.studio",
        "fraug.teach",
    ]
    assert len((SRC / "surfaces/page.py").read_text().splitlines()) < 350


def test_the_chat_tools_never_go_through_the_page():
    modules = imported_modules(SRC / "surfaces/mcp.py")
    assert "fraug.surfaces.page" not in modules and "fraug.surfaces.desk" not in modules
    assert "fraug.surfaces.studio" in modules


@pytest.mark.parametrize("surface", SURFACES)
def test_no_surface_opens_library_or_cache_files_itself(surface):
    """Items, runs and the chain cache are read through the engine and sources."""
    text = (SRC / surface).read_text()
    for path in (
        '/ "library"',
        '"input.png"',
        '"item.json"',
        "traits-all.json",
        '"data" / "sources"',
    ):
        assert path not in text, f"{surface} opens {path} itself"


def test_studio_and_desk_know_nothing_of_http():
    for name in ("studio.py", "desk.py", "app.py"):
        modules = imported_modules(SRC / "surfaces" / name)
        assert not {m for m in modules if m.startswith("http")}, name


def test_teaching_sits_between_the_studio_and_the_page():
    """page -> app -> desk, teach -> studio -> engine. Nothing points back up."""
    above = ("http", "fraug.surfaces.page", "fraug.surfaces.app", "fraug.surfaces.desk")
    for name in TEACH:
        found = {m for m in imported_modules(SRC / name) if m.startswith(above)}
        assert not found, f"{name} imports {found}"
    for name in (
        "surfaces/studio.py",
        *(f"engine/{p.name}" for p in (SRC / "engine").glob("*.py")),
    ):
        assert not {m for m in imported_modules(SRC / name) if m.startswith("fraug.teach")}, name


def test_the_gallery_knows_only_the_pack_and_sources():
    for path in (SRC / "gallery").glob("*.py"):
        above = ("fraug.engine", "fraug.teach", "fraug.surfaces")
        found = {m for m in imported_modules(path) if m.startswith(above)}
        assert not found, f"gallery/{path.name} imports {found}"


def test_only_the_gallery_knows_where_shared_skins_are():
    """Everything else asks Gallery. The wizard creates the files through it too."""
    for path in SRC.rglob("*.py"):
        if path.parent.name != "gallery":
            text = path.read_text()
            for where in ('"picks"', '"approved.json"', '/ "gallery"', 'fingerprints.txt"'):
                assert where not in text, f"{path.relative_to(SRC)} names {where} itself"


def test_teaching_pays_only_through_studio_make():
    """One place in teach/ makes pictures: Review's redo and restart, both Studio.make."""
    for name in TEACH:
        text = (SRC / name).read_text()
        assert "engine.run(" not in text, name
        assert "studio.make(" not in text or name == "teach/review.py", name


def test_v1_run_code_is_gone():
    assert not (SRC / "generate.py").exists()
    for path in SRC.rglob("*.py"):
        assert "fraug.generate" not in imported_modules(path), path


def test_only_the_engine_calls_the_image_model():
    """make_fal_model (the paid call) is built in exactly one place: engine.fal_for."""
    users = sorted(
        str(p.relative_to(SRC)) for p in SRC.rglob("*.py") if "make_fal_model" in p.read_text()
    )
    assert users == ["engine/__init__.py", "engine/fal.py"]


def test_bakeoff_builds_one_capped_engine_per_model(tmp_path):
    from fraug.character import load_default
    from fraug.engine import Config, ModelResult
    from fraug.surfaces.bakeoff import CANDIDATES, engine_for

    sent = []

    def fake_for(cfg):
        def make():
            def model(images, prompt, n, shape="auto"):
                sent.append((cfg.model, n, shape))
                return ModelResult(images=[png_bytes() for _ in range(n)])

            return model

        return make

    config = Config("base/model", 0.04, 2, 20.0, list(load_default().references))
    ledger = tmp_path / "data" / "ledger.jsonl"
    for candidate in CANDIDATES[:2]:
        engine = engine_for(
            candidate, config, load_default(), tmp_path, ledger, make_model=fake_for
        )
        assert engine.config.model == candidate.model
        assert engine.config.price_per_image_usd == candidate.price_per_image_usd
        item = engine.add_meme(png_bytes(), "sample.png", today=datetime.now().date())
        from fraug.engine import Job

        engine.run(Job(item))
        assert (tmp_path / "data" / "bakeoff").is_dir()
    assert [m for m, _, _ in sent] == [c.model for c in CANDIDATES[:2]]
    assert len(ledger.read_text().splitlines()) == 2  # both runs logged in your one ledger


def test_the_skill_reads_the_character_and_nothing_needs_it():
    """It's made from the pack and two lists (commands, chat tools), and only a command runs it."""
    allowed = ("fraug.character", "fraug.engine.prompts", "fraug.skill")
    for path in (SRC / "skill").glob("*.py"):
        fraug = {m for m in imported_modules(path) if m.startswith("fraug")}
        assert not {m for m in fraug if not m.startswith(allowed)}, path.name
    for path in SRC.rglob("*.py"):
        if path.parent.name != "skill" and "kit" not in path.parts:  # a project's kit may
            assert not {m for m in imported_modules(path) if m.startswith("fraug.skill")}, path


def test_nothing_needs_the_kit():
    """It makes and updates projects from outside: the tool works the same without it."""
    for path in SRC.rglob("*.py"):
        if "kit" not in path.relative_to(SRC).parts:
            found = {m for m in imported_modules(path) if m.startswith("fraug.kit")}
            assert not found, f"{path.relative_to(SRC)} imports {found}"
    below = ("fraug.character", "fraug.engine.prompts", "fraug.kit", "fraug.skill", "fraug.sources")
    for path in (SRC / "kit").glob("*.py"):
        fraug = {m for m in imported_modules(path) if m.startswith("fraug")}
        assert not {m for m in fraug if not m.startswith(below)}, path.name
