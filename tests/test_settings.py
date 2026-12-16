import json
import stat

import pytest

from fraug.engine.settings import PLACEHOLDER, SettingsMissing, init, load, main


def test_nothing_set_up_means_run_init_first(tmp_path):
    with pytest.raises(SettingsMissing, match="make init"):
        load(tmp_path)


def test_init_saves_cap_and_key_locally_and_privately(tmp_path):
    init(tmp_path, cap=25, workers=3, key="abc:123")
    settings = load(tmp_path)
    assert settings.monthly_cap_usd == 25.0 and settings.workers == 3
    assert "FAL_KEY=abc:123" in (tmp_path / ".env").read_text()
    saved = json.loads((tmp_path / "data" / "settings.json").read_text())
    assert saved["monthly_cap_usd"] == 25.0
    assert "abc:123" not in json.dumps(saved)  # the key lives only in .env
    for path in (tmp_path / ".env", tmp_path / "data" / "settings.json"):
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_init_without_a_key_leaves_a_placeholder_and_is_not_ready(tmp_path):
    init(tmp_path, cap=10, workers=4)
    assert f"FAL_KEY={PLACEHOLDER}" in (tmp_path / ".env").read_text()
    with pytest.raises(SettingsMissing, match="FAL_KEY"):
        load(tmp_path)


def test_rerunning_init_keeps_the_key_and_other_env_lines(tmp_path):
    (tmp_path / ".env").write_text("OTHER=1\nFAL_KEY=keep:me\n")
    init(tmp_path, cap=30, workers=2)
    env = (tmp_path / ".env").read_text()
    assert "OTHER=1" in env and "FAL_KEY=keep:me" in env
    assert load(tmp_path).monthly_cap_usd == 30.0


def test_settings_deleted_later_means_init_again(tmp_path):
    init(tmp_path, cap=10, workers=4, key="k:1")
    (tmp_path / "data" / "settings.json").unlink()
    with pytest.raises(SettingsMissing, match="make init"):
        load(tmp_path)


@pytest.mark.parametrize("cap", [0, -5, 100_001])
def test_cap_must_be_a_sane_number(tmp_path, cap):
    with pytest.raises(ValueError):
        init(tmp_path, cap=cap, workers=4, key="k:1")


def test_cli_init_needs_a_cap_when_not_interactive(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert main(["init"], root=tmp_path) == 2
    assert "CAP=" in capsys.readouterr().out


def test_cli_check_reports_without_printing_the_key(tmp_path, capsys):
    init(tmp_path, cap=15, workers=4, key="secret:value")
    assert main(["check"], root=tmp_path) == 0
    out = capsys.readouterr().out
    assert "$15" in out and "secret" not in out
    (tmp_path / ".env").unlink()
    assert main(["check"], root=tmp_path) == 1
