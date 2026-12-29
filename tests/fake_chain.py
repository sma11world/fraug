"""A stand-in for Koios and IPFS, and the asset IDs the tests use. Never reaches the network."""

from conftest import FIRST_POLICY, png_bytes

from fraug.sources.cardano import fingerprint

NAME_23 = "546f795f3030303233"
FP_23 = "asset1u2vaaz4fl4h20mczs2d5mjxujsqm28aasp9m5p"
NAME_26 = "546f795f3030303236"
FP_26 = "asset175r9zde00a7v03ac56mrf7ylkfm09vhhwehmr2"
# Another Cardano collection, stored CIP-25 v2 style: name hex keys, traits as a mapping.
OTHER_POLICY = "ab" * 28
OTHER_NAME = "46696775726530303031"  # 10 bytes, like a real name
OTHER_ENTRY = {
    "image": "https://example.invalid/figure.png",
    "attributes": {"Hat": "Beanie", "Level": 3},
}


class FakeChain:
    """Stands in for Koios and IPFS; counts calls so caching can be checked."""

    def __init__(self, policy=FIRST_POLICY):
        self.policy = policy
        self.json_calls = []
        self.byte_calls = []

    def get_json(self, url, params=None, json_body=None):
        self.json_calls.append(url)
        if url.endswith("/policy_asset_list"):
            offset = int(params.get("offset", 0))
            rows = [
                {"asset_name": NAME_23, "fingerprint": fingerprint(self.policy, NAME_23)},
                {"asset_name": NAME_26, "fingerprint": fingerprint(self.policy, NAME_26)},
            ]
            return rows if offset == 0 else []
        if url.endswith("/asset_info"):
            policy, name = json_body["_asset_list"][0]
            if policy == OTHER_POLICY:
                return [{"minting_tx_metadata": {"721": {policy: {name: OTHER_ENTRY}}}}]
            ascii_name = bytes.fromhex(name).decode()
            return [
                {
                    "asset_name": name,
                    "fingerprint": fingerprint(self.policy, name),
                    "minting_tx_metadata": {
                        "721": {
                            self.policy: {
                                ascii_name: {
                                    "name": "Figure #00023",
                                    "image": ["ipfs://QmFake", "Cid"],
                                    "mediaType": "image/png",
                                    "Attributes": ["Antenna", "Purple Background", "Open Eyes"],
                                }
                            }
                        }
                    },
                }
            ]
        raise AssertionError(url)

    def get_bytes(self, url):
        self.byte_calls.append(url)
        assert url.endswith("/QmFakeCid") or url == OTHER_ENTRY["image"]
        return png_bytes(size=(80, 80))
