"""Your local settings: the fal key and your spending cap. Never committed, never shared.

    python -m fraug.settings init --cap 20 [--workers 4] [--key-prompt]   # make init CAP=20
    python -m fraug.settings check                                       # make check-init

The key goes in `.env` (FAL_KEY=...), everything else in `data/settings.json`. Both are
gitignored and readable only by you. Every paid command refuses to start until init has run.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER = "your-fal-key-here"
MAX_CAP_USD = 100_000
KEYS_URL = "https://fal.ai/dashboard/keys"


class SettingsMissing(RuntimeError):
    """Local settings are missing or incomplete; `make init` fixes it."""


@dataclass(frozen=True)
class Settings:
    monthly_cap_usd: float
    workers: int


def settings_file(root: Path) -> Path:
    return Path(root) / "data" / "settings.json"


def env_file(root: Path) -> Path:
    return Path(root) / ".env"


def _read_env(root: Path) -> list[str]:
    path = env_file(root)
    return path.read_text().splitlines() if path.exists() else []


def read_key(root: Path) -> str | None:
    for line in _read_env(root):
        name, _, value = line.partition("=")
        if name.strip() == "FAL_KEY":
            value = value.strip().strip("\"'")
            return value if value and value != PLACEHOLDER else None
    return None


def _write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def load(root: Path = ROOT) -> Settings:
    path = settings_file(root)
    if not path.exists():
        raise SettingsMissing("No local settings yet. Run `make init` first (it asks your cap).")
    try:
        data = json.loads(path.read_text())
        settings = Settings(float(data["monthly_cap_usd"]), int(data["workers"]))
    except (ValueError, KeyError, TypeError) as error:
        raise SettingsMissing(f"{path} is unreadable ({error}). Run `make init` again.") from error
    if read_key(root) is None:
        raise SettingsMissing(
            f"No FAL_KEY in .env. Paste your own key from {KEYS_URL} into .env "
            "(FAL_KEY=...), then run `make check-init`."
        )
    return settings


def init(root: Path, *, cap: float, workers: int, key: str | None = None) -> Settings:
    cap = float(cap)
    if not 0 < cap <= MAX_CAP_USD:
        raise ValueError(f"The monthly cap must be more than $0 and at most ${MAX_CAP_USD:,}.")
    if not 1 <= int(workers) <= 16:
        raise ValueError("Workers must be between 1 and 16.")
    settings = Settings(cap, int(workers))
    path = settings_file(root)
    try:  # keep other keys, e.g. the active collection (fraug.registry)
        data = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        data = {}
    data.update({"monthly_cap_usd": cap, "workers": settings.workers})
    _write_private(path, json.dumps(data, indent=1) + "\n")
    lines = [line for line in _read_env(root) if line.partition("=")[0].strip() != "FAL_KEY"]
    if key:
        lines.append(f"FAL_KEY={key.strip()}")
    else:
        lines.append(f"FAL_KEY={read_key(root) or PLACEHOLDER}")
    _write_private(env_file(root), "\n".join(lines) + "\n")
    return settings


def status(root: Path) -> tuple[bool, str]:
    try:
        settings = load(root)
    except SettingsMissing as error:
        return False, str(error)
    return True, (
        f"Ready: cap ${settings.monthly_cap_usd:g}/month, {settings.workers} batch workers, "
        "fal key set in .env (not shown)."
    )


def require(root: Path = ROOT) -> Settings:
    """For paid commands: the settings, or a plain message and exit when init hasn't run."""
    try:
        return load(root)
    except SettingsMissing as error:
        print(error, file=sys.stderr)
        raise SystemExit(2) from error


def main(argv: list[str], *, root: Path = ROOT) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="fraug.settings", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    setup = sub.add_parser("init")
    setup.add_argument("--cap", type=float, help="monthly spending cap in USD")
    setup.add_argument("--workers", type=int, help="SKINs made at once by make batch")
    setup.add_argument("--key-prompt", action="store_true", help="ask for the key (hidden)")
    sub.add_parser("check")
    args = parser.parse_args(argv)

    if args.command == "check":
        ok, message = status(root)
        print(message)
        return 0 if ok else 1

    interactive = sys.stdin.isatty()
    cap = args.cap
    if cap is None:
        if not interactive:
            print("Say how much you're willing to spend a month: make init CAP=20")
            return 2
        cap = float(input("Monthly spending cap in USD (the tool stops there): $"))
    workers = args.workers
    if workers is None:
        try:
            workers = load(root).workers
        except SettingsMissing:
            workers = 4
    key = None
    if read_key(root) is None and (args.key_prompt or interactive):
        import getpass

        key = getpass.getpass(f"fal key from {KEYS_URL} (hidden; Enter to add it later): ")
    try:
        init(root, cap=cap, workers=workers, key=key or None)
    except ValueError as error:
        print(error)
        return 2
    ok, message = status(root)
    print(message)
    if not ok:
        print("Settings saved; only the key is missing.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
