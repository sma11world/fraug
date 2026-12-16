import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_config_holds_the_model_only():
    config = json.loads((ROOT / "config.json").read_text())
    assert config["tries_per_run"] == 3
    assert "monthly_cap_usd" not in config  # each user's own cap lives in data/settings.json
    assert "references" not in config  # the character's own, in character/character.toml
