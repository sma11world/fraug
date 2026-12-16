"""The character's NFT collections, and the one controlled way to add one.

    make add-collection                       # step by step, asks for the policy ID only
    make add-collection POLICY=<hex> YES=1    # same checks, no prompts (ACTIVATE=1 to switch)
    make use-collection SLUG=<slug>           # the active collection
    make collections                          # list them

A collection is a folder, `character/collections/<slug>/`, whose `collection.toml` holds its
policy, its `[source]` facts and the rules taught for it. The slug is the first 8 hex digits of
the policy: never typed, so it can never hold a readable name. Its fingerprints (hashes only) and
its approved SKINs go in the same folder (fraug.gallery.Gallery). Spec: spec/SPEC-sources.md.

Each wizard step is a plain function (input in, result or one-sentence error out), so every bad
input is tested without a terminal. Reads public chain data only (Koios), never signs anything.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from fraug.character import (
    CharacterError,
    CollectionRules,
    Source,
    load_character,
    save_collection,
    set_default_collection,
)

ROOT = Path(__file__).resolve().parents[3]
SLUG_LEN = 8
MAX_ASSETS = 100_000
MAX_TRIES = 3
_HEX = re.compile(r"^[0-9a-f]+$")


class StepError(ValueError):
    """A wizard step can't go on; the message says what to do, in one sentence."""


class NoCollection(StepError):
    """The character has no NFT collection, which is fine: a mascot needs none."""

    def __init__(self):
        super().__init__(
            "This character has no NFT collection yet. Add one with `fraug add-collection`."
        )


@dataclass(frozen=True)
class Entry:
    """One collection as the tools see it: what's on-chain and where its files go."""

    policy: str
    slug: str
    assets: int
    added: str
    default: bool = False  # active until you choose another; its figure and drops are copied

    @property
    def short(self) -> str:
        return f"{self.policy[:6]}…{self.policy[-4:]}"

    def cache_dir(self, root: Path) -> Path:
        """Local chain cache: the index and each NFT's image and traits (re-downloadable)."""
        return Path(root) / "data" / "sources" / self.slug

    def all_traits(self, root: Path) -> dict[str, list[str]]:
        """Every asset's traits by fingerprint, from the cache's traits-all.json (the batch
        pilot leans on assets whose traits needed a rule)."""
        path = self.cache_dir(root) / "traits-all.json"
        if not path.is_file():
            raise ValueError(
                f"No trait list for {self.slug} yet: --pilot needs {path.relative_to(root)}."
            )
        return json.loads(path.read_text())

    def gallery(self, root: Path):
        """Its shared SKINs (fraug.gallery.Gallery)."""
        from fraug.gallery import Gallery

        return Gallery.at(self.slug, root)


def slug_for(policy: str) -> str:
    return policy[:SLUG_LEN]


def character_dir(root: Path) -> Path:
    return Path(root) / "character"


def collection_file(root: Path, slug: str) -> Path:
    return character_dir(root) / "collections" / slug / "collection.toml"


# --- the registry ----------------------------------------------------------------------------


def load_all(root: Path = ROOT) -> list[Entry]:
    """Every collection of the character, the default one first. Raises StepError if
    character/ isn't valid (the message lists what's wrong)."""
    try:
        character = load_character(character_dir(root))
    except CharacterError as error:
        raise StepError(f"character/ isn't valid:\n{error}") from error
    entries = [
        Entry(
            policy=rules.policy,
            slug=rules.slug,
            assets=rules.source.assets,
            added=rules.source.added,
            default=rules.slug == character.default_collection,
        )
        for rules in character.collections.values()
    ]
    return sorted(entries, key=lambda e: (not e.default, e.slug))


@cache
def registered_policies(root: Path = ROOT) -> frozenset[str]:
    try:
        return frozenset(e.policy for e in load_all(root))
    except StepError:
        return frozenset()


def active(root: Path = ROOT) -> Entry:
    """The collection the tools work on: data/settings.json `collection`, else the character's
    default collection. Raises NoCollection if it has none."""
    entries = load_all(root)
    if not entries:
        raise NoCollection
    slug = _read_settings(root).get("collection")
    if slug is None:
        return next(e for e in entries if e.default)
    found = next((e for e in entries if e.slug == slug), None)
    if found is None:
        raise StepError(
            f"The active collection {slug} isn't one of the character's collections. Run "
            "`make collections` to see them, then `make use-collection SLUG=…`."
        )
    return found


def make_active_collection(root: Path = ROOT):
    """The real network-backed cardano.Collection for the active entry. For a character without
    a collection it belongs to none: it reads any NFT by its full unit hex."""
    from fraug.sources.cardano import make_collection

    try:
        entry = active(root)
    except NoCollection:
        return make_collection(Path(root) / "data" / "sources" / "other", "")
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
    from fraug.engine.settings import _write_private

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
    from fraug.sources.cardano import RETRY_WAITS_S, Collection, fingerprint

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
    """The files step 5 writes, in the order they are put in place (collection.toml last: until
    it's there, the collection isn't registered)."""
    return [
        entry.cache_dir(root) / "index.json",
        entry.gallery(root).fingerprints_file,
        entry.gallery(root).picks_file,
        collection_file(root, entry.slug),
    ]


def summary(root: Path, entry: Entry, *, first: bool = False) -> str:
    """first: it's the character's first collection, so it becomes the default."""
    files = "\n".join(f"  {p.relative_to(root)}" for p in plan(root, entry))
    if first:
        files += "\n  character/character.toml   (default_collection)"
        carried = "."
    else:
        carried = " (the default collection's dropped traits and figure carry over)."
    return (
        f"Policy:  {entry.short}\n"
        f"Slug:    {entry.slug}   (its folder name everywhere)\n"
        f"Assets:  {entry.assets:,}\n"
        f"Writes:\n{files}\n"
        f"Once merged, its gallery is public. It starts with no trait rules: teach\n"
        f"them for this collection{carried}"
    )


def new_rules(root: Path, entry: Entry) -> CollectionRules:
    """A new collection's rules: no trait rules and no variants (they're taught for it); the
    default collection's figure, dropped words and dropped traits."""
    default = load_character(character_dir(root)).collection
    return CollectionRules(
        slug=entry.slug,
        policy=entry.policy,
        figure=default.figure,
        traits={},
        dropped_words=default.dropped_words,
        dropped_traits=default.dropped_traits,
        variants=(),
        source=Source(chain="cardano", assets=entry.assets, added=entry.added),
    )


def write(root: Path, entry: Entry, rows: list[dict]) -> None:
    """Step 5: the cache and picks files to temp names first, then moved into place, then
    collection.toml (validated, atomic). If anything fails part way, the collection isn't
    registered yet and running the wizard again redoes it."""
    rules = new_rules(root, entry)
    contents = [
        json.dumps(rows),
        "".join(f"{fp}\n" for fp in sorted({r["fingerprint"] for r in rows})),
        None,  # approved.json: kept if it exists (other contributors' picks), else empty
    ]
    staged = []
    for path, text in zip(plan(root, entry)[:3], contents, strict=True):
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
    first = not load_all(root)
    try:
        path = save_collection(character_dir(root), rules)
    except CharacterError as error:
        raise StepError(f"The new collection.toml isn't valid:\n{error}") from error
    if first:
        try:
            set_default_collection(character_dir(root), entry.slug)
        except (CharacterError, OSError) as error:
            path.unlink()  # a collection that nothing calls the default isn't valid
            raise StepError(str(error)) from error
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
    first = not load_all(root)
    say(summary(root, entry, first=first))
    if scripted and not yes:
        say("Nothing written: add YES=1 to write these files.")
        return 2
    if not scripted and not confirm("Add this collection?", False):
        say("Nothing written.")
        return 1

    # 5. write
    try:
        write(root, entry, rows)
    except StepError as error:
        say(f"{error}\nNothing registered: run `make add-collection` again.")
        return 2
    say(f"Added collection {entry.slug}.")

    # 6. active?
    if first:
        say("It's the first one, so it's the default and the active one.")
    elif activate if scripted else confirm("Make it the active collection now?", True):
        set_active(root, entry.slug)
        say(f"Active collection: {entry.slug}.")

    # 7. next steps
    say(
        "Next:\n"
        "  1. Make SKINs (`make run`, or `make batch N=…`) and approve keepers on the REVIEW tab.\n"
        "  2. `make check-gallery` should say gallery OK.\n"
        f"  3. Commit character/collections/{entry.slug}/, then open a pull request."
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
        f"{'  (default)' if e.default else ''}"
        for e in entries
    ]
    return "\n".join(lines + ["* = active"]) if lines else str(NoCollection())


def main(argv: list[str], *, root: Path = ROOT) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="fraug.sources.registry", description=__doc__.splitlines()[0]
    )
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
    from fraug.sources.cardano import http_get_json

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
