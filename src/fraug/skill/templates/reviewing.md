# Reviewing SKINs

How Claude looks at new SKINs before a person does, so the person only confirms. It's free:
Claude reads the pictures itself. Run the commands in the tool's folder.

**Never approve or redo on your own.** Your verdicts show on the page's REVIEW tab with the card
marked and the reasons ticked; the person presses the button.

## The first look

1. `.venv/bin/fraug prescreen list --limit 20` prints one JSON line per waiting SKIN: the figure,
   the tries of its newest run, its traits and the rules they trigger.
2. Open the figure and **every try** at full size. Thumbnails hide the misses that matter.
3. Judge each try against the figure, with the checks below. A run passes if **one** try meets
   every rule.
4. Record one verdict per SKIN:
   - `.venv/bin/fraug prescreen record <item> --run <n> --try <best try> --verdict pass`
   - `.venv/bin/fraug prescreen record <item> --run <n> --verdict redo --reasons <keys> --note "<what you saw>"`
5. Tell the person how many passed, which you'd redo and why.

Reason keys, separated by commas: {chips}. The note is shown on the card, so write it for the
person. When unsure, say redo and why: they can clear it with one click, but nobody looks twice
at a wrong pass.

## What to check

1. It's {a_name} at first glance: {description}. Compare with `../assets/{picture}`.
2. The rules for every SKIN in `rules.md` hold.
<!-- if collection -->
3. Each rule in the line's `trait_rules` and `variant_rules` holds.
<!-- end -->
4. Everything else comes from the figure: costume, colors, props, backdrop. Nothing is invented.
<!-- if checks -->

### For {name}

{checks}
<!-- end -->
<!-- if examples -->

### Example pairs

`../assets/examples/` has pairs of the same NFT: `<key>-bad.webp` was rejected,
`<key>-good.webp` approved. Look at them before your first verdict.
<!-- end -->

## Learning this person's eye

- `.venv/bin/fraug prescreen score` shows how often your verdicts matched the person's. Look
  again at each of its `misses` and tell them what you think the unwritten rule is. A miss that
  repeats is a rule to propose (`contributing.md`).
- **Backtest before you're trusted.** `.venv/bin/fraug prescreen list --backtest 20 --since <date>`
  lists SKINs already decided, with the decision hidden. Judge them the same way, add
  `--backtest` to each `record`, then run `.venv/bin/fraug prescreen score --backtest`. Pick a
  date after the last rule change: older decisions followed other rules.
