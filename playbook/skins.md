# SKIN playbook — v1 (2026-11-30)

Learned from 505 SKINs (493 approved, 60 set aside at some point) and the redo notes written during review.
Used by the generator via `src/fraug/playbook.py`.

## What the data says

- One try with the frog-first prompt was approved first time **73%** of the time (old 3-try prompt: 26%).
- Misses cluster on a few traits. How often each needed a redo or set-aside, and how many of the 3,332 NFTs in the collection have it:

| Trait | Needed a redo | In the collection |
|---|---|---|
| Snorkel | 61% | 420 |
| Angry Eyes | 62% | 318 |
| Grey Body | 60% | 314 |
| Clown Head | 58% | 167 |
| Yellow Head | 61% | 140 |
| Cheese Head | 73% | 104 |
| Fly Tongue | 75% | 89 |
| Yellow Tag / Sma11world Tag | 58–70% | 238 |

- Near-zero trouble: Space Fighter Suit, Bullish Blue Laser, 8Ball Head, Lizard Head, Purple Body.
- The most-used redo notes: "more frog" (44×, now built in), "black out lenses", "remove the small round glasses", "remove the VR set", "relaxed posture, arms at sides".

## Rules for every SKIN (already in the prompt)

1. Fraug's frog head: big round white eyes on top of a wide flat head, long wide flat mouth.
2. Mostly green clay; the NFT's colors as patches.
3. Keep the NFT's clothing, accessories, headwear, horns, hair, tail, props and background color.
4. Slim arms in proportion.

## New rules learned from the picks

5. **Eyes are never doubled or seen through lenses.** The most common reject: fraug's eyes drawn above *and* behind glasses or goggles. Approved versions have **opaque, dark lenses** and fraug's real eyes sitting on top. (Snorkel, Charles Glasses, Meme Glasses, VR.)
6. **Relaxed pose:** arms at the sides, hands not raised to the face.
7. **One accessory per spot:** when the NFT has glasses *and* a VR set, keep the one in the NFT and don't add the other. (From the "remove the glasses" / "remove the VR set" notes.)

## Per-trait instructions

| Trait | Instruction |
|---|---|
| Snorkel | Orange snorkel mask worn on the forehead **or** over the eyes with **solid black lenses**; fraug's eyes stay on top, never visible through the mask. |
| Angry Eyes | Fraug's own round white eyes with a **heavy, slanted clay brow** over each; no squinting "X" eyes, no glasses unless the NFT has them. |
| Grey Body | Grey clay patches over fraug's green body (green still shows on the face and chest); not an all-grey rat body. |
| Clown Head | Green curly clown-hair tufts at the sides of fraug's head; no clown nose. |
| Yellow Head | The yellow goes on the hood/headwear, not on fraug's face; the face stays green. |
| Cheese Head | A yellow cheese-wedge hat with holes sitting on top of fraug's head; the face stays green. |
| Fly Tongue | A small black fly held in the corner of fraug's flat mouth, tongue barely showing; no teeth. |
| Green Lab Nose | Dropped (no noses). |
| Platypus / Red Space Sword Tail | Keep the tail visible behind fraug's shoulder, in proportion. |

## Decisions (2026-11-30)

1. Ear tags: **none** on new SKINs. 2. Ears: **none** (no mouse or animal ears, not on the hood either).
3. Noses: **none**, including clown noses; Green Lab Nose dropped. 4. Teeth: **banned**. 5. Whiskers: **banned**.

## v2 (2026-12-07): learned from 1,628 playbook-era SKINs

- 92% needed no retry. The clearest repeat in the 135 retries: **animal face painted onto fraug**
  (Kong, Black/Orange Cat Head): the rejected try had a muzzle or face mask over fraug's face, the
  approved one a plain hood. New general rule: hoods are plain, no animal face, muzzle, snout patch,
  mouth or mask on fraug; the face from the eyes down stays green.
- New per-trait rules: Kong, Black Cat Head, Orange Cat Head, Green Octopus Head.
- **Reject reasons:** in the review grid, a rejected card shows Ears · Nose/muzzle · Teeth/whiskers ·
  Eyes/lenses · Glow/background · Not frog enough · Other. Ticking one adds a targeted fix to that
  redo and records it.
- **`make rules`** writes `playbook/report.md`: retry rate, reasons, the traits that fail most and
  rule candidates. Re-run it after a few hundred reviews and turn candidates into rules here.

## v2.1 (2026-12-08): cat and octopus heads are faces, not hoods

The v2 rules called Black/Orange Cat Head and Green Octopus Head hoods. Comparing rejects with
approved tries shows they are the figure's **face** inside whatever hood it wears:

| Trait | Rejected tries | Approved tries → rule |
|---|---|---|
| Black Cat Head | Black cat face left in the hood opening, or a black band across fraug's face | Face fully green, no black on it; keep only the headwear |
| Orange Cat Head | Orange patches or whisker marks on fraug's face, cat face drawn on the hood | Face green, no cat marks; keep only the headwear |
| Green Octopus Head | Tentacles draped over the forehead | A few short tentacles hanging from cheeks and jaw like a beard, nothing over eyes or forehead |
