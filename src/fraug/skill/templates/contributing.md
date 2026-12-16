<!-- if collection -->
# Sharing SKINs and teaching {name}
<!-- end -->
<!-- if no_collection -->
# Changing {name}
<!-- end -->

Everything here is free except making the pictures. Run the commands in the tool's folder. Commit
or push only when the person asks.

<!-- if home -->
<!-- if collection -->
The project is {home}: SKINs and rules are shared there by pull request.
<!-- end -->
<!-- if no_collection -->
The project is {home}: rules are changed there by pull request.
<!-- end -->

<!-- end -->
<!-- if collection -->
## Share SKINs

Only SKINs of {name}'s own collections are shared. `.venv/bin/fraug collections` lists them.

1. The person approves on the page. That writes `gallery/<fingerprint>.webp` and an entry in
   `picks/approved.json`, both in `character/collections/<slug>/`. If the gallery already has a
   SKIN of that NFT made elsewhere, the page shows both and asks.
   `.venv/bin/fraug gallery` finishes anything that was interrupted.
2. `.venv/bin/fraug check-gallery` must say `gallery OK`.
3. On a new branch, commit only that folder's `gallery/` and `picks/`. Never commit `.env`,
   `data/`, `library/`, `collection/` or `character/refs/mine/`.
<!-- if home -->
4. Open a pull request. Say how many SKINs it adds, and the agreement from
   `.venv/bin/fraug prescreen score` if Claude looked first. The same check runs there.
<!-- end -->

A shared SKIN is never deleted. Replacing one needs a reason.

## Make many at once

`.venv/bin/fraug batch 20` makes SKINs for 20 NFTs of the active collection that don't have one.
**It's paid:** give the estimate and ask first. It stops at the monthly cap. Adding `--prefetch`
makes nothing and only downloads the NFT pictures, slowly and free.

## Teach a trait

When a trait keeps coming out wrong, the collection needs a rule for it. The loop is on the page,
at http://127.0.0.1:8765/teach: see what keeps failing, write the rule with rejected and approved
pictures beside it, try it (paid), judge again.

Claude can study the evidence and propose a rule. **Only the person saves it**, on the page:

1. `.venv/bin/fraug teach list` prints the traits that need a rule.
2. `.venv/bin/fraug teach show "<trait>"` prints its record, rule, notes and picture paths. Open the
   pictures.
3. `.venv/bin/fraug teach propose "<trait>" --text "<the rule>" --why "<what you saw>"`

Write a rule as one or two plain sentences about what the {name} shows.
`.venv/bin/fraug rules` writes the whole record to `playbook/report.md`, which stays local.

<!-- end -->
## Change a rule for every SKIN

Rules for every SKIN and the redo reasons are in `character/rules.toml`. People edit that file by
hand, then run `.venv/bin/fraug check-character`.
<!-- if home -->
Propose it as a pull request, with rejected and approved examples named by fingerprint.
<!-- end -->

## Add a collection

`.venv/bin/fraug add-collection` asks for a Cardano policy ID, checks it and shows a summary before
<!-- if collection -->
it writes anything. `.venv/bin/fraug use-collection <slug>` switches to it. A new collection starts
with no trait rules: make and review some SKINs, then teach it.
<!-- end -->
<!-- if no_collection -->
it writes anything. {name} then gets a shared gallery, fingerprints work, and traits that keep
coming out wrong can be taught their own rules. Run `.venv/bin/fraug skill` again afterwards.
<!-- end -->

## Publish this skill again

After rules or words change, the maintainer runs `.venv/bin/fraug skill` in the tool's folder to
write the skill again, then commits it.
