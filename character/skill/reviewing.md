Check, in this order:

1. **Frog head first.** Wide flat clay frog head, big round white eyes sitting *on top*, long
   wide flat mouth. The head's outline must read as a frog at a glance. A big hood, hair or
   fur mass wrapping the whole head hides that outline: that is "Not frog enough" (`frog`),
   even when every detail is right.
2. **Eyes once** (`eyes`). Fraug's two white eyes appear exactly once. No extra eyes, spider
   dots or the figure's eyes behind glasses. Lenses are solid and dark; at most one eyewear item.
3. **Nothing banned** (`ears`, `muzzle`, `teeth`). Ears only where a rule allows them: rat ears
   (the generator picks none, small or big per NFT: see the line's `variant_rules`), floppy
   dog ears, small cat ears. No nose, muzzle or snout, no teeth, whiskers or tags. No hood unless
   a trait rule asks for one (Shark's hoodie), and never fur or hair. The face from the eyes down
   is green clay.
4. **Backdrop** (`background`). A flat bright wall in the figure's own background color. No
   black, glow, halo, vignette or fog.
5. **The costume is the figure's** (`other`, say what). Headwear color, clothing, lettering,
   props and eyewear come from the figure. Missing glasses the figure wears, or costume colors
   that aren't the figure's, is a miss.

What went wrong in each example pair's bad one:

| Pair | Problem |
|---|---|
| `eyes` | Extra eyes: the figure's spider-eye dots drawn under fraug's eyes, inside a hood. |
| `eyewear` | Two eyewear items stacked (pixel shades over round glasses). |
| `background` | Black backdrop with a glow around the character instead of the figure's flat color. |
| `frog` | A fur hood wraps the whole head, so the frog outline is lost; the approved one shows the plain green frog head. |

Learned from comparing Claude's verdicts with the owner's (2026-12-10, 28 blind backtest runs):

- On runs decided **before** the current rules existed, agreement was 50%: Claude rejected
  black or glowing backdrops, a cream chin and extra eye dots that were approved back then. Always
  backtest with `--since`.
- On runs under the current rules, agreement was 31%. Most misses were "Not frog enough"
  rejects that Claude passed: hoods and hair masses that hide the frog head outline (now check 1).
