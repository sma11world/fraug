# Teaching

A new trait often comes out wrong in the same way until the [collection](collections.md) has a rule
for it. Teaching is that loop, at http://127.0.0.1:8765/teach (`make run`, then **Teach a trait**):

1. **Review as usual.** In REVIEW, tick why a SKIN is wrong or type a note. Both are kept as
   evidence, as are the approvals.
2. **See what needs a rule.** A trait is listed when at least 5 of its NFTs were judged, 20% or
   more failed, and that's at least 1.5 times the collection's own rate. Each NFT counts once, by
   its first try under the current rule.
3. **Write the rule**, with the rejected and approved pictures beside it. **Preview prompt** shows
   exactly what would be sent. **Save rule** writes one line in that collection's
   `collection.toml`; the next picture uses it, on the page and in chat, with no restart.
4. **Try it** (paid) makes one new try for up to 5 waiting or set-aside SKINs that don't have the
   rule yet. The count and cost are on the button, and your cap still applies.
5. **Judge those.** The trait's record starts again with each rule, so it shows whether the new one
   works.

Claude can help with step 3 for free. It reads the evidence and pictures and proposes a rule, which
waits on the page until a person saves it. No command saves a rule:

```sh
.venv/bin/fraug teach list                  # traits that need a rule (--all for every trait)
.venv/bin/fraug teach show "<trait>"        # its record, rule, notes and picture paths
.venv/bin/fraug teach propose "<trait>" --text "…" --why "…"
```

Star the approved SKINs that show a trait best: they're saved by fingerprint in
`character/collections/<slug>/trait-guide.json`, for people and Claude to judge by. They're never
sent to the image model.

## Share rules

Rules and the guide are shared through git, so commit `character/` after teaching; your evidence and
proposals stay in `library/` and `data/`. Open a pull request that changes the collection's
`collection.toml`, or `character/rules.toml` for rules that apply to every SKIN, with approved and
rejected examples. `make check-character` says whether the files are valid. How a rule was learned
goes in `character/skill/history.md`.
