# Collections

A character doesn't need a pfp collection: pictures, memes and any Cardano pfp work without one.
Having one adds three things: `asset1…` fingerprints and **Random**, a shared gallery, and
[rules for its traits](teaching.md).

## Add a collection

It takes one input, the Cardano policy ID, and every step is checked before the next:

```sh
make add-collection                        # asks for the policy ID, checks it, asks before writing
make add-collection POLICY=<hex> YES=1     # the same checks with no prompts (ACTIVATE=1 to switch)
make collections                           # list them; * marks the active one
make use-collection SLUG=<slug>            # switch the page, batch and chat tools to it
```

What it checks: the ID is 56 hex characters (an asset unit is turned into its policy only after you
say yes; an `asset1…` fingerprint can't be), the policy isn't added yet, and the policy has assets
on-chain (read-only Koios lookup, at most 100,000). It shows a summary and writes nothing until you
say yes (the default is no).

The tools work on one collection at a time. The first one you add is the default.

A collection is named by the first 8 characters of its policy (its slug). It's never typed, so it
can't carry a readable name. Its files:

| Path | What |
|---|---|
| `character/collections/<slug>/collection.toml` | policy, `[source]` (chain, asset count, date added) and the rules taught for it |
| `character/collections/<slug>/traits.json` | optional: [traits written by hand](#when-a-collection-has-no-traits) |
| `character/collections/<slug>/picks/fingerprints.txt` | its fingerprints, which CI checks gallery files against |
| `character/collections/<slug>/picks/approved.json` | which try was approved for each SKIN |
| `character/collections/<slug>/gallery/<fp>.webp` | approved SKINs |
| `data/sources/<slug>/` | local cache of its index and pfp images (not committed; downloads itself again) |

A new collection starts with no trait rules: they're taught for each collection. From the default
collection it takes the figure's wording and the traits that are never drawn.

## When a collection has no traits

Trait rules need traits, and some collections have none in their on-chain metadata. Write them
yourself in `character/collections/<slug>/traits.json`, by fingerprint:

```json
{
  "asset1…": ["Top Hat", "Round Eyes"],
  "asset1…": ["Crown", "Sword"]
}
```

A pfp may be left out. The file is only used for pfps with no traits on-chain, and a pfp gets its
traits when you first open it, so write them before making SKINs. `make check-character` says
whether the file is valid, and `make check-gallery` whether every pfp is in the collection.

## Contribute SKINs

1. Make and approve SKINs on the page (REVIEW tab, **♥ Approve**). Approving writes
   `gallery/<fp>.webp` and an entry in `picks/approved.json`, both in the collection's folder. Your
   full-size PNG goes to `collection/skins/<slug>/`, which stays local. If the gallery already has
   a SKIN of that pfp made elsewhere, the page shows both and asks; **Replace it** changes the
   shared one. **Unlock** keeps the shared SKIN until you approve another try.
2. `make check-gallery` says `gallery OK`.
3. Open a pull request with only that folder's `gallery/` and `picks/`, and for a new collection
   its `collection.toml` and `traits.json` too. CI checks that each file is
   named by a fingerprint of that collection, its size and format, that it has a picks entry and
   that it carries no photo metadata.

CI never lets a SKIN be deleted, or renamed onto another pfp. Replacing one is flagged and needs a
reason in the pull request. To have a SKIN taken down, open an issue: only the project's owner can
merge that. Before opening the pull request, `.venv/bin/fraug check-gallery --against origin/main`
runs the same comparison.

REVIEW's **Approved** tab shows the whole shared gallery, also in a new clone, and a pfp that
already has a SKIN says so before you pay for another.

PFPs are referred to only by asset fingerprint: never by a readable name, in files, commits or pull
requests.
