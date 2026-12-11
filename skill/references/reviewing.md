# Reviewing SKINs (Claude's first look)

How Claude judges a SKIN before a person does. The rules themselves are in `rules.md`; this is
how to apply them, with pictures.

## Look properly

- Open the figure (`figure` in the prescreen line) and **every try** at full size with the Read
  tool. Thumbnails hide the misses that matter: a second pair of eyes behind a lens, small
  ears behind the head, a glow at the edges.
- A run passes if **one** try meets every rule; record that try with `--try`.
- Judge the try against the figure: everything below should come from the figure, nothing
  should be invented.

## Check, in this order

1. **Frog head first.** Wide flat clay frog head, big round white eyes sitting *on top*, long
   wide flat mouth. The head's outline must read as a frog at a glance. A big hood, hair or
   fur mass wrapping the whole head hides that outline: that is "Not frog enough" (`frog`),
   even when every detail is right.
2. **Eyes once** (`eyes`). Fraug's two white eyes appear exactly once. No extra eyes, spider
   dots or the figure's eyes behind glasses. Lenses are solid and dark; at most one eyewear item.
3. **Nothing banned** (`ears`, `muzzle`, `teeth`). Ears only where a rule allows them: rat ears
   (the generator picks none, small or big per NFT: see the line's `variant_rules`), floppy
   dog ears, small cat ears. No nose, muzzle or snout, no teeth, whiskers or tags. No hood unless
   a trait rule asks for one (Shark's hoodie), and never fur or hair. The face from the eyes down is green clay.
4. **Backdrop** (`background`). A flat bright wall in the figure's own background color. No
   black, glow, halo, vignette or fog.
5. **The costume is the figure's** (`other`, say what). Headwear color, clothing, lettering,
   props and eyewear come from the figure. Missing glasses the figure wears, or costume colors
   that aren't the figure's, is a miss.
6. **Trait rules.** Each rule in the line's `trait_rules` and `variant_rules` must hold.

## Example pairs (`assets/examples/`)

Each pair is the same NFT: the try a person rejected, then the one they approved.

| Pair | What went wrong in the bad one |
|---|---|
| `eyes-bad` / `eyes-good` | Extra eyes: the figure's spider-eye dots drawn under fraug's eyes, inside a hood. |
| `eyewear-bad` / `eyewear-good` | Two eyewear items stacked (pixel shades over round glasses). |
| `background-bad` / `background-good` | Black backdrop with a glow around the character instead of the figure's flat color. |
| `frog-bad` / `frog-good` | A fur hood wraps the whole head, so the frog outline is lost; the approved one shows the plain green frog head. |

## Recording

- Pass: `--verdict pass --try <best>`. Add a `--note` only if something is borderline.
- Redo: `--verdict redo --reasons <keys>` and a short `--note` saying what you saw ("clear
  lenses, eyes show behind them"). The note is shown on the card, so write it for the person.
- When unsure, say redo with your reason in the note: the person sees the card pre-marked and
  can clear it with one click. A wrong pass is never seen again.

## Calibrating to the person

People's taste is not fully written down. After the person reviews, `make prescreen-score`
lists the `misses`. Look at each again with the person's decision in mind, and tell them what
you think the unwritten rule is. When the same miss repeats, it is a rule candidate (see
"Proposing a rule" in `SKILL.md`).

First calibration (2026-12-10, 28 blind backtest runs from the maintainer's library):

- On runs decided **before** the current rules existed, agreement was 50%: Claude rejected
  black/glowing backdrops, a cream chin and extra eye dots that were approved back then. Always
  backtest with `--since`.
- On runs under the current rules, agreement was 31%. Most misses were "Not frog enough"
  rejects that Claude passed: the person rejected hoods and hair masses that hide the frog head
  outline (now check 1 above). Claude also flagged two approved tries with big rat ears; since 2026-12-10 rat ears
  are allowed (with variety), so those are no longer misses.
