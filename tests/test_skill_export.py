from fraug.playbook import GENERAL, TRAITS
from fraug.skill_export import ROOT, export


def test_export_writes_the_skill_with_the_generators_own_rules(tmp_path):
    (tmp_path / "LICENSE").write_text("keep me")
    export(tmp_path, project="me/fraug", skill="me/fraug-skin", root=ROOT)
    skill = (tmp_path / "SKILL.md").read_text()
    assert skill.startswith("---\nname: fraug-skin\n")
    assert "https://github.com/me/fraug.git" in skill and "{project" not in skill
    assert "git clone https://github.com/me/fraug-skin.git" in (tmp_path / "README.md").read_text()
    rules = (tmp_path / "references" / "rules.md").read_text()
    assert GENERAL in rules and all(rule in rules for rule in TRAITS.values())
    assert (tmp_path / "references" / "lingo.md").is_file()
    assert "assets/examples/" in (tmp_path / "references" / "reviewing.md").read_text()
    playbook = (tmp_path / "references" / "playbook.md").read_text()
    assert playbook.startswith("> **History, not the rules.**")
    pairs = {p.name for p in (tmp_path / "assets" / "examples").iterdir()}
    assert {"eyes-bad.webp", "eyes-good.webp", "frog-bad.webp", "frog-good.webp"} <= pairs
    for name in pairs:  # every pair named in the reviewer's guide exists
        assert name.split("-")[0] in (tmp_path / "references" / "reviewing.md").read_text()
    assert (tmp_path / "assets" / "fraug-original.png").stat().st_size > 0
    assert (tmp_path / "LICENSE").read_text() == "keep me"
