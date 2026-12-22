"""NFT collections on Cardano: asset IDs, the index, and NFT images.

The character's collections live in character/collections/<slug>/ (fraug.sources.registry);
every lookup here is given the policy it works on.

Any other Cardano NFT works too when given by its full unit hex (policy + name): it is looked up
the same way but never indexed, never picked at random and never goes in the shared gallery.

Reads public data only (Koios API + IPFS gateways), never signs or sends anything on-chain.
Assets are only ever named by ID (asset1... fingerprint or hex), never by readable name.
"""

import hashlib
import json
import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

KOIOS = "https://api.koios.rest/api/v1"
# Public gateways rate-limit; try them in order.
IPFS_GATEWAYS = (
    # Tested 2026-11-26: these served images while the Protocol Labs gateways below
    # (ipfs.io, dweb.link, w3s.link, nftstorage.link share one rate limit) answered 429.
    "https://ipfs.blockfrost.dev/ipfs/",
    "https://ipfs.filebase.io/ipfs/",
    "https://gw.ipfs-lens.dev/ipfs/",
    "https://gateway.pinata.cloud/ipfs/",
    "https://ipfs.io/ipfs/",
    "https://dweb.link/ipfs/",
)
# Public gateways and Koios answer 429 under load; wait and try again this many rounds.
RETRY_WAITS_S = (3, 8, 20, 45)
_PAGE = 1000
_HEX = re.compile(r"^[0-9a-f]*$")
_BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"

GetJson = Callable[..., object]  # (url, params=None, json_body=None) -> parsed JSON
GetBytes = Callable[[str], bytes]


# --- CIP-14 fingerprints (bech32 of blake2b-160(policy || name)) ---------------------------


def _polymod(values: list[int]) -> int:
    gen = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for value in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ value
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def _hrp_expand(hrp: str) -> list[int]:
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def _to_5bit(data: bytes) -> list[int]:
    acc, bits, out = 0, 0, []
    for byte in data:
        acc = (acc << 8) | byte
        bits += 8
        while bits >= 5:
            bits -= 5
            out.append((acc >> bits) & 31)
    if bits:
        out.append((acc << (5 - bits)) & 31)
    return out


def fingerprint(policy_hex: str, name_hex: str) -> str:
    digest = hashlib.blake2b(bytes.fromhex(policy_hex + name_hex), digest_size=20).digest()
    data = _to_5bit(digest)
    polymod = _polymod(_hrp_expand("asset") + data + [0] * 6) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return "asset1" + "".join(_BECH32[d] for d in data + checksum)


def _valid_fingerprint(text: str) -> bool:
    if not text.startswith("asset1") or len(text) != 44:
        return False
    data = text[6:]
    if any(c not in _BECH32 for c in data):
        return False
    return _polymod(_hrp_expand("asset") + [_BECH32.index(c) for c in data]) == 1


# --- parsing what the user typed -------------------------------------------------------------

_BAD_ID = (
    "That isn't an asset ID from the collection. Paste the asset1… fingerprint, the full unit hex "
    "(policy + asset name), or the asset name hex."
)

_POLICY_FINGERPRINT = re.compile(r"^([0-9a-f]{56})\s*[\s:/.]\s*(asset1\S+)$")


def _not_here(policy: str) -> str:
    where = f"the active collection ({policy[:6]}…{policy[-4:]})" if policy else "the collection"
    return (
        f"That fingerprint isn't in {where}. For an NFT of another policy, put its policy ID "
        "before the fingerprint (<policy ID> asset1…), or paste its full unit hex."
    )


# A fingerprint is a hash: only a collection's list says which asset it is.
NO_INDEX = (
    "This character has no NFT collection yet. Add one first with `fraug add-collection`, or "
    "paste the NFT's full unit hex (policy + asset name)."
)


def _with_policy(text: str) -> tuple[str, str] | None:
    """(policy, fingerprint) for "<policy ID> asset1…" (a space, ":", "/" or "." between),
    the way to name an NFT of another policy by its fingerprint; None for anything else."""
    match = _POLICY_FINGERPRINT.match(text.strip().lower())
    if not match:
        return None
    if not _valid_fingerprint(match[2]):
        raise ValueError(_BAD_ID)
    return match[1], match[2]


def parse_asset_id(text: str, policy: str) -> tuple[str, str]:
    """Return ("fingerprint", fp), ("name", name_hex) or, for another policy, ("unit", unit_hex).

    `policy` is the collection being worked on (the active one); its units read as names.

    Raises ValueError otherwise."""
    value = text.strip().lower()
    if value.startswith("asset1"):
        if _valid_fingerprint(value):
            return ("fingerprint", value)
        raise ValueError(_BAD_ID)
    if not value or not _HEX.match(value) or len(value) % 2:
        raise ValueError(_BAD_ID)
    if len(value) > 64:  # policy (56) + name; names are at most 32 bytes (64 hex)
        name = value[56:]
        if not name or len(name) > 64:
            raise ValueError(_BAD_ID)
        return ("name", name) if value[:56] == policy else ("unit", value)
    if len(value) == 56 and value == policy:
        raise ValueError("That's the collection's policy ID. Paste one asset's ID instead.")
    return ("name", value)


# --- CIP-68 NFTs: a labelled name (CIP-67) and metadata kept in a datum ----------------------

_LABEL = re.compile(r"^0([0-9a-f]{4})([0-9a-f]{2})0")
_NFT_LABELS = (222, 444)  # an NFT and a rich fungible token: the ones people hold


def _crc8(data: bytes) -> int:
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc << 1 ^ 0x07) & 0xFF if crc & 0x80 else crc << 1
    return crc


def _is_helper(name_hex: str) -> bool:
    """A labelled token that isn't an NFT itself, such as the reference token (100) that holds
    an NFT's metadata, or a royalty token (500)."""
    match = _LABEL.match(name_hex)
    if not match or _crc8(bytes.fromhex(match[1])) != int(match[2], 16):
        return False
    return int(match[1], 16) not in _NFT_LABELS


def _plain(value: dict) -> object:
    """A datum value from Koios ({"bytes": …}, {"list": …}, {"map": …}) as plain data."""
    if "bytes" in value:
        return bytes.fromhex(value["bytes"]).decode(errors="replace")
    if "list" in value:
        return [_plain(item) for item in value["list"]]
    if "map" in value:
        return {str(_plain(pair["k"])): _plain(pair["v"]) for pair in value["map"]}
    return value.get("int")


def _cip68_entry(info: dict) -> dict | None:
    """The asset's CIP-68 metadata, shaped like a CIP-25 entry; None if it has none."""
    for datum in (info.get("cip68_metadata") or {}).values():
        try:
            entry = _plain(datum["fields"][0])
        except (KeyError, IndexError, TypeError, AttributeError, ValueError):
            continue
        if isinstance(entry, dict):
            return entry
    return None


# --- the collection --------------------------------------------------------------------------


@dataclass(frozen=True)
class Asset:
    fingerprint: str
    name_hex: str
    policy: str

    @property
    def unit(self) -> str:
        return self.policy + self.name_hex


class Collection:
    """One policy's NFTs. With policy "" it's no collection: it only looks up full unit hexes."""

    def __init__(
        self,
        cache_dir: Path,
        *,
        policy: str,
        get_json: GetJson,
        get_bytes: GetBytes,
        retry_waits: tuple[float, ...] = RETRY_WAITS_S,
        sleep=time.sleep,
    ):
        self.cache_dir = Path(cache_dir)
        self.policy = policy
        self._get_json = get_json
        self._get_bytes = get_bytes
        self.retry_waits = retry_waits
        self._sleep = sleep
        self._index: list[Asset] | None = None

    def index(self) -> list[Asset]:
        if not self.policy:
            raise ValueError(NO_INDEX)
        if self._index is None:
            path = self.cache_dir / "index.json"
            if path.exists():
                rows = json.loads(path.read_text())
                unique = {r["fingerprint"]: r for r in rows}
                if len(unique) != len(rows):  # an old cache with duplicates: fetch it again
                    rows = self._download_index()
                    path.write_text(json.dumps(rows))
            else:
                rows = self._download_index()
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(rows))
            self._index = [Asset(r["fingerprint"], r["name_hex"], self.policy) for r in rows]
        return self._index

    def _download_index(
        self, *, max_assets: int | None = None, progress: Callable[[int], None] | None = None
    ) -> list[dict]:
        """Every asset once. Pages are requested in a fixed order (without one, Koios pages
        overlap: the first cache had 706 duplicates and was missing as many assets).

        Raises ValueError past max_assets; progress(count) after each page."""
        seen: dict[str, dict] = {}
        offset = 0
        while True:
            page = self._koios(
                f"{KOIOS}/policy_asset_list",
                params={
                    "_asset_policy": self.policy,
                    "order": "asset_name.asc",
                    "offset": offset,
                    "limit": _PAGE,
                },
            )
            for r in page:
                # skip the nameless royalty token and CIP-68's helper tokens
                if r.get("asset_name") and not _is_helper(r["asset_name"]):
                    seen[r["fingerprint"]] = {
                        "fingerprint": r["fingerprint"],
                        "name_hex": r["asset_name"],
                    }
            if progress:
                progress(len(seen))
            if max_assets is not None and len(seen) > max_assets:
                raise ValueError(f"The policy has more than {max_assets:,} assets.")
            if len(page) < _PAGE:
                return sorted(seen.values(), key=lambda row: row["name_hex"])
            offset += _PAGE

    def resolve(self, text: str) -> Asset:
        named = _with_policy(text)
        if named and named[0] != self.policy:
            return self._elsewhere(*named)
        if named:
            text = named[1]
        kind, value = parse_asset_id(text, self.policy)
        if kind == "unit":  # another collection: no index, the chain lookup checks it exists
            policy, name = value[:56], value[56:]
            return Asset(fingerprint(policy, name), name, policy)
        for asset in self.index():
            if (kind == "fingerprint" and asset.fingerprint == value) or (
                kind == "name" and asset.name_hex == value
            ):
                return asset
        if kind == "fingerprint":
            raise ValueError(_not_here(self.policy))
        raise ValueError("That asset isn't in the collection.")

    def _elsewhere(self, policy: str, fp: str) -> Asset:
        """An NFT of another policy, found by its fingerprint in that policy's list (read once
        from Koios, then cached beside this collection's)."""
        other = Collection(
            self.cache_dir.parent / policy[:8],
            policy=policy,
            get_json=self._get_json,
            get_bytes=self._get_bytes,
            retry_waits=self.retry_waits,
            sleep=self._sleep,
        )
        for asset in other.index():
            if asset.fingerprint == fp:
                return asset
        short = f"{policy[:6]}…{policy[-4:]}"
        raise ValueError(f"That fingerprint isn't in policy {short}. Check both IDs.")

    def random(self, rng: random.Random | None = None) -> Asset:
        return (rng or random).choice(self.index())

    def is_cached(self, asset: Asset) -> bool:
        return (self.cache_dir / f"{asset.fingerprint}.png").exists() and (
            self.cache_dir / f"{asset.fingerprint}.json"
        ).exists()

    def fetch(self, asset: Asset) -> tuple[bytes, list[str]]:
        """The NFT's image bytes and trait list, downloaded once then cached."""
        image_path = self.cache_dir / f"{asset.fingerprint}.png"
        meta_path = self.cache_dir / f"{asset.fingerprint}.json"
        if image_path.exists() and meta_path.exists():
            return image_path.read_bytes(), json.loads(meta_path.read_text())["traits"]

        info = self._koios(
            f"{KOIOS}/asset_info", json_body={"_asset_list": [[asset.policy, asset.name_hex]]}
        )
        if not info:
            raise ValueError("The blockchain lookup found nothing for that asset.")
        cid, traits = _image_and_traits(info[0], asset.name_hex, asset.policy)
        image = self._download_url(cid) if cid.startswith("http") else self._download_ipfs(cid)

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        image_path.write_bytes(image)
        meta_path.write_text(json.dumps({"unit": asset.unit, "cid": cid, "traits": traits}))
        return image, traits

    def _download_ipfs(self, cid: str) -> bytes:
        errors = []
        for wait in (0, *self.retry_waits):
            if wait:
                self._sleep(wait)
            for gateway in IPFS_GATEWAYS:
                try:
                    return self._get_bytes(gateway + cid)
                except Exception as error:  # noqa: BLE001 - try the next gateway
                    errors.append(f"{gateway.split('/')[2]}: {str(error)[:80]}")
        raise RuntimeError("Couldn't download the NFT image. " + "; ".join(errors[-6:]))

    def _download_url(self, url: str) -> bytes:
        try:
            return self._get_bytes(url)
        except Exception as error:  # noqa: BLE001 - say where it failed
            raise RuntimeError(f"Couldn't download the NFT image: {str(error)[:120]}") from error

    def _koios(self, url: str, **kwargs):
        """Koios call that waits and retries when rate-limited."""
        for wait in (0, *self.retry_waits):
            if wait:
                self._sleep(wait)
            try:
                return self._get_json(url, **kwargs)
            except Exception as error:  # noqa: BLE001 - retry only rate limits
                if "429" not in str(error) or wait == self.retry_waits[-1]:
                    raise


def _image_and_traits(info: dict, name_hex: str, policy: str) -> tuple[str, list[str]]:
    entry = _cip68_entry(info)
    if entry is None:
        try:
            by_policy = info["minting_tx_metadata"]["721"][policy]
            # CIP-25 v1 keys assets by readable name, v2 by name hex.
            entry = by_policy.get(name_hex) or by_policy[bytes.fromhex(name_hex).decode()]
        except (KeyError, TypeError, AttributeError, UnicodeDecodeError) as error:
            raise ValueError("That asset has no image metadata on-chain.") from error
    image = entry.get("image")
    if isinstance(image, list) and all(isinstance(part, str) for part in image):
        image = "".join(image)
    if not isinstance(image, str) or not image:
        raise ValueError("That asset has no image metadata on-chain.")
    if image.startswith(("https://", "http://")) and "/ipfs/" not in image:
        return image, _traits(entry)  # hosted off IPFS: fetched as is
    cid = re.sub(r"^(https?://[^/]+/)?(ipfs://)?(ipfs/)?", "", image)
    traits = _traits(entry)
    return cid, traits


# Metadata keys that hold files, not traits. The trait list sits under a collection-specific key,
# so it is found by shape (a list of plain strings) rather than by name.
_NOT_TRAITS = {"image", "files", "src"}


def _traits(entry: dict) -> list[str]:
    for key, value in entry.items():
        if key in _NOT_TRAITS or not isinstance(value, list):
            continue
        if value and all(isinstance(item, str) for item in value):
            return list(value)
    # Other collections often keep traits as a mapping ({"Hat": "Beanie", ...}).
    for key, value in entry.items():
        if key in _NOT_TRAITS or not isinstance(value, dict) or not value:
            continue
        if all(isinstance(v, str | int | float) for v in value.values()):
            return [f"{k}: {v}" for k, v in value.items()]
    return []


def http_get_json(url, params=None, json_body=None):
    """Koios over the network (httpx: this Python build has no CA bundle for urllib)."""
    import httpx

    with httpx.Client(timeout=60) as client:
        if json_body is not None:
            response = client.post(url, json=json_body)
        else:
            response = client.get(url, params=params)
    response.raise_for_status()
    return response.json()


def http_get_bytes(url: str) -> bytes:
    import httpx

    with httpx.Client(timeout=90, follow_redirects=True) as client:
        response = client.get(url)
    response.raise_for_status()
    return response.content


def make_collection(cache_dir: Path, policy: str) -> Collection:
    """The real collection, reading Koios and IPFS over the network with httpx."""
    return Collection(cache_dir, policy=policy, get_json=http_get_json, get_bytes=http_get_bytes)
