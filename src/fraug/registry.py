"""The registered NFT collections, and the one controlled way to add one.

    make add-collection                       # step by step, asks for the policy ID only
    make add-collection POLICY=<hex> YES=1    # same checks, no prompts (ACTIVATE=1 to switch)
    make use-collection SLUG=<slug>           # the active collection
    make collections                          # list them

A collection is `collections/<slug>.json` (tracked), where the slug is the first 8 hex digits of
its policy: never typed, so it can never hold a readable name. Its fingerprints (hashes only) go
in `picks/<slug>/fingerprints.txt`, its approved SKINs in `gallery/<slug>/`. The first collection
keeps the paths it had before collections existed (`legacy_paths`). Spec: SPEC-collections.md.

Each wizard step is a plain function (input in, result or one-sentence error out), so every bad
input is tested without a terminal. Reads public chain data only (Koios), never signs anything.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG_LEN = 8
MAX_ASSETS = 100_000
MAX_TRIES = 3
_HEX = re.compile(r"^[0-9a-f]+$")


class StepError(ValueError):
    """A wizard step can't go on; the message says what to do, in one sentence."""


@dataclass(frozen=True)
class Entry:
    policy: str
    slug: str
    assets: int
    added: str
    legacy_paths: bool = False

    @property
    def short(self) -> str:
        return f"{self.policy[:6]}…{self.policy[-4:]}"

    def cache_dir(self, root: Path) -> Path:
        base = Path(root) / "data" / "nft"
        return base if self.legacy_paths else base / self.slug

    def gallery_dir(self, root: Path) -> Path:
        base = Path(root) / "gallery"
        return base if self.legacy_paths else base / self.slug

    def picks_dir(self, root: Path) -> Path:
        base = Path(root) / "picks"
        return base if self.legacy_paths else base / self.slug

    def picks_file(self, root: Path) -> Path:
        return self.picks_dir(root) / "approved.json"

    def fingerprints_file(self, root: Path) -> Path:
        return self.picks_dir(root) / "fingerprints.txt"

    def skins_dir(self, root: Path) -> Path:
        base = Path(root) / "collection" / "skins"
        return base if self.legacy_paths else base / self.slug


def slug_for(policy: str) -> str:
    return policy[:SLUG_LEN]


def registry_dir(root: Path) -> Path:
    return Path(root) / "collections"


# --- the registry ----------------------------------------------------------------------------


def _read_entry(path: Path) -> Entry:
    try:
        data = json.loads(path.read_text())
        entry = Entry(
            policy=str(data["policy"]),
            slug=str(data["slug"]),
            assets=int(data["assets"]),
            added=str(data["added"]),
            legacy_paths=bool(data.get("legacy_paths", False)),
        )
    except (ValueError, KeyError, TypeError) as error:
        raise StepError(f"{path.name} is unreadable ({error}).") from error
    problems = entry_problems(entry, path.stem)
    if problems:
        raise StepError(f"{path.name}: {problems[0]}")
    return entry


def entry_problems(entry: Entry, file_stem: str) -> list[str]:
    problems = []
    if len(entry.policy) != 56 or not _HEX.match(entry.policy):
        problems.append("policy must be 56 lower-case hex characters")
    elif entry.slug != slug_for(entry.policy):
        problems.append(f"slug must be the policy's first {SLUG_LEN} characters")
    if entry.slug != file_stem:
        problems.append("the file name must be the slug")
    if entry.assets < 1:
        problems.append("assets must be at least 1")
    return problems


def load_all(root: Path = ROOT) -> list[Entry]:
    """Every registered collection, the legacy one first. Raises StepError on a bad file."""
    folder = registry_dir(root)
    entries = [_read_entry(p) for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []
    if sum(e.legacy_paths for e in entries) > 1:
        raise StepError("Only one collection can use the legacy paths.")
    return sorted(entries, key=lambda e: (not e.legacy_paths, e.slug))


@cache
def registered_policies(root: Path = ROOT) -> frozenset[str]:
    from fraug.nft import POLICY_ID

    try:
        return frozenset({POLICY_ID, *(e.policy for e in load_all(root))})
    except StepError:
        return frozenset({POLICY_ID})


def for_unit(entries: list[Entry], unit: str | None) -> Entry | None:
    if not unit:
        return None
    return next((e for e in entries if unit[:56] == e.policy), None)


def active(root: Path = ROOT) -> Entry:
    """The collection the tools work on: data/settings.json `collection`, else the legacy one."""
    entries = load_all(root)
    if not entries:
        raise StepError("No collections registered. Run `make add-collection`.")
    slug = _read_settings(root).get("collection")
    if slug is None:
        return next((e for e in entries if e.legacy_paths), entries[0])
    found = next((e for e in entries if e.slug == slug), None)
    if found is None:
        raise StepError(
            f"The active collection {slug} isn't in collections/. Run `make collections` to see "
            "what is, then `make use-collection SLUG=…`."
        )
    return found


def make_active_collection(root: Path = ROOT):
    """The real network-backed nft.Collection for the active entry."""
    from fraug.nft import make_collection

    entry = active(root)
    return make_collection(entry.cache_dir(root), entry.policy)


# --- settings (data/settings.json holds the active slug next to the cap) ------------------


def _settings_path(root: Path) -> Path:
    return Path(root) / "data" / "settings.json"


def _read_settings(root: Path) -> dict:
    path = _settings_path(root)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except ValueError:
        return {}


def set_active(root: Path, slug: str) -> Entry:
    entry = next((e for e in load_all(root) if e.slug == slug.strip().lower()), None)
    if entry is None:
        raise StepError(f"No collection {slug!r}. Run `make collections` to see the slugs.")
    from fraug.settings import _write_private

    data = _read_settings(root)
    data["collection"] = entry.slug
    _write_private(_settings_path(root), json.dumps(data, indent=1) + "\n")
    return entry


# --- wizard steps (pure) -------------------------------------------------------------------


def read_policy(text: str) -> tuple[str, bool]:
    """Step 1. Returns (policy, needs_confirm); needs_confirm when it came from an asset unit."""
    value = text.strip().lower()
    if value.startswith("0x"):
        value = value[2:]
    if not value:
        raise StepError("Paste the policy ID: 56 hex characters (0-9, a-f).")
    if value.startswith("asset1"):
        raise StepError(
            "That's an asset fingerprint, which can't be turned back into a policy. Paste the "
            "policy ID, or an asset's full unit hex."
        )
    if not _HEX.match(value):
        bad = sorted({c for c in value if c not in "0123456789abcdef"})
        raise StepError(
            f"A policy ID is hex only (0-9, a-f); this has {' '.join(repr(c) for c in bad[:5])}."
        )
    if len(value) == 56:
        return value, False
    if len(value) > 56 and len(value) % 2 == 0 and len(value) <= 56 + 64:
        return value[:56], True
    raise StepError(f"A policy ID is 56 hex characters; this is {len(value)}.")


def check_registry(root: Path, policy: str) -> Entry | None:
    """Step 2. The existing entry for this policy, or None. Raises on a slug clash."""
    slug = slug_for(policy)
    for entry in load_all(root):
        if entry.policy == policy:
            return entry
        if entry.slug == slug:
            raise StepError(
                f"Collection {slug} already exists with a different policy ({entry.short}). Two "
                "policies share their first 8 characters: the owner has to settle this by hand."
            )
    return None


def fetch_assets(
    policy: str,
    *,
    get_json,
    progress: Callable[[int], None] | None = None,
    retry_waits: tuple[float, ...] | None = None,
    sleep=None,
) -> list[dict]:
    """Step 3. Every asset of the policy from Koios (fingerprint + name hex), checked."""
    from fraug.nft import RETRY_WAITS_S, Collection, fingerprint

    kwargs = {"retry_waits": RETRY_WAITS_S if retry_waits is None else retry_waits}
    if sleep is not None:
        kwargs["sleep"] = sleep
    probe = Collection(
        Path(os.devnull), policy=policy, get_json=get_json, get_bytes=lambda url: b"", **kwargs
    )
    try:
        rows = probe._download_index(max_assets=MAX_ASSETS, progress=progress)
    except ValueError as error:
        raise StepError(f"{error} That's more than fraug has been tested with.") from error
    except Exception as error:  # noqa: BLE001 - network trouble, said plainly
        raise StepError(f"Couldn't reach Koios to check the policy: {str(error)[:120]}") from error
    if not rows:
        raise StepError("That policy has no assets on-chain. Check you copied the whole ID.")
    for row in rows:
        if fingerprint(policy, row["name_hex"]) != row["fingerprint"]:
            raise StepError("Koios returned a fingerprint that doesn't match its asset. Try again.")
    return rows


def plan(root: Path, entry: Entry) -> list[Path]:
    """The files step 5 writes, in the order they are put in place (the registry file last)."""
    return [
        entry.cache_dir(root) / "index.json",
        entry.fingerprints_file(root),
        entry.picks_file(root),
        registry_dir(root) / f"{entry.slug}.json",
    ]


def summary(root: Path, entry: Entry) -> str:
    files = "\n".join(f"  {p.relative_to(root)}" for p in plan(root, entry))
    return (
        f"Policy:  {entry.short}\n"
        f"Slug:    {entry.slug}   (its folder name everywhere)\n"
        f"Assets:  {entry.assets:,}\n"
        f"Writes:\n{files}\n"
        f"Once merged, its gallery/{entry.slug}/ is public. New collections get the general\n"
        "SKIN rules only: the trait rules were tuned on the first collection."
    )


def write(root: Path, entry: Entry, rows: list[dict]) -> None:
    """Step 5: every file to a temp name first, then all moved into place, registry last.

    If a move fails part way, nothing is registered yet and running the wizard again redoes it."""
    contents = [
        json.dumps(rows),
        "".join(f"{fp}\n" for fp in sorted({r["fingerprint"] for r in rows})),
        None,  # approved.json: kept if it exists (other contributors' picks), else empty
        json.dumps(asdict(entry), indent=1) + "\n",
    ]
    staged = []
    for path, text in zip(plan(root, entry), contents, strict=True):
        if text is None:
            if path.exists():
                continue
            text = "{}\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text)
        staged.append((tmp, path))
    for tmp, path in staged:
        tmp.replace(path)
    registered_policies.cache_clear()


# --- the wizard ----------------------------------------------------------------------------


def wizard(
    root: Path,
    *,
    ask: Callable[[str], str],
    say: Callable[[str], None],
    get_json,
    policy_arg: str | None = None,
    yes: bool = False,
    activate: bool = False,
    today: date | None = None,
    retry_waits: tuple[float, ...] | None = None,
) -> int:
    """`make add-collection`. With policy_arg and yes it never asks. Returns an exit code."""
    scripted = policy_arg is not None

    def confirm(question: str, default: bool) -> bool:  # interactive only
        answer = ask(f"{question} [{'Y/n' if default else 'y/N'}] ").strip().lower()
        return default if not answer else answer in ("y", "yes")

    # 1. policy
    policy = None
    for _ in range(1 if scripted else MAX_TRIES):
        text = policy_arg if scripted else ask("Policy ID (56 hex characters): ")
        try:
            candidate, from_unit = read_policy(text)
        except StepError as error:
            say(str(error))
            continue
        if from_unit:
            short = f"{candidate[:6]}…{candidate[-4:]}"
            if scripted:
                say(f"That's an asset ID; pass its policy ({short}) instead.")
                return 2
            if not confirm(f"That's an asset ID. Its policy is {short}. Use that?", False):
                continue
        policy = candidate
        break
    if policy is None:
        say("Stopped: no policy ID. Run `make add-collection` again when you have it.")
        return 2

    # 2. already added?
    try:
        existing = check_registry(root, policy)
    except StepError as error:
        say(str(error))
        return 2
    if existing:
        say(f"Collection {existing.slug} ({existing.short}) is already added.")
        if activate if scripted else confirm("Make it the active collection?", False):
            set_active(root, existing.slug)
            say(f"Active collection: {existing.slug}.")
        return 0

    # 3. on-chain check
    say("Checking the policy on-chain (Koios, read-only)…")
    try:
        rows = fetch_assets(
            policy,
            get_json=get_json,
            progress=lambda n: say(f"  {n:,} assets so far"),
            retry_waits=retry_waits,
        )
    except StepError as error:
        say(str(error))
        return 2
    entry = Entry(
        policy=policy,
        slug=slug_for(policy),
        assets=len(rows),
        added=(today or date.today()).isoformat(),
    )

    # 4. summary and confirm
    say(summary(root, entry))
    if scripted and not yes:
        say("Nothing written: add YES=1 to write these files.")
        return 2
    if not scripted and not confirm("Add this collection?", False):
        say("Nothing written.")
        return 1

    # 5. write
    write(root, entry, rows)
    say(f"Added collection {entry.slug}.")

    # 6. active?
    if activate if scripted else confirm("Make it the active collection now?", True):
        set_active(root, entry.slug)
        say(f"Active collection: {entry.slug}.")

    # 7. next steps
    say(
        "Next:\n"
        "  1. Make SKINs (`make run`, or `make batch N=…`) and approve keepers on the REVIEW tab.\n"
        "  2. `make check-gallery` should say gallery OK.\n"
        f"  3. Commit collections/{entry.slug}.json, picks/{entry.slug}/ and "
        f"gallery/{entry.slug}/, then open a pull request."
    )
    return 0


def describe(root: Path = ROOT) -> str:
    entries = load_all(root)
    try:
        current = active(root).slug
    except StepError:
        current = None
    lines = [
        f"{'*' if e.slug == current else ' '} {e.slug}  {e.short}  {e.assets:>7,} assets"
        f"{'  (first collection)' if e.legacy_paths else ''}"
        for e in entries
    ]
    return "\n".join(lines + ["* = active"]) if lines else "No collections registered."


def main(argv: list[str], *, root: Path = ROOT) -> int:
    import argparse

    parser = argparse.ArgumentParser(prog="fraug.registry", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    add.add_argument("--policy")
    add.add_argument("--yes", action="store_true")
    add.add_argument("--activate", action="store_true")
    use = sub.add_parser("use")
    use.add_argument("slug", nargs="?")
    sub.add_parser("list")
    args = parser.parse_args(argv)

    try:
        if args.command == "list":
            print(describe(root))
            return 0
        if args.command == "use":
            if not args.slug:
                print("Say which one: make use-collection SLUG=<slug>\n" + describe(root))
                return 2
            entry = set_active(root, args.slug)
            print(f"Active collection: {entry.slug} ({entry.short}).")
            return 0
    except StepError as error:
        print(error)
        return 2

    if args.policy is None and not sys.stdin.isatty():
        print("No terminal to ask in: make add-collection POLICY=<hex> YES=1")
        return 2
    from fraug.nft import http_get_json

    return wizard(
        root,
        ask=input,
        say=print,
        get_json=http_get_json,
        policy_arg=args.policy or None,
        yes=args.yes,
        activate=args.activate,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
