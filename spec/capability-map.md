# Capability Map: fraug V2 — a character-agnostic PFP skill and harness

Status: approved 2026-12-14; every module implemented and accepted by 2026-12-15. `../SPEC.md`
describes the result. V1, the starting point, is at the git tag `v1`.

## Goals (from the owner)

1. **Skill**: a PFP skill that runs in an AI chat and makes a PFP, or reworks an uploaded meme,
   for entertainment, product and marketing.
2. **Harness**: anyone can fork it and make a PFP skill for their own character on a standard
   pipeline. Anyone can also extend this skill: teach it a new NFT collection the way the first
   one was taught, then publish the images. It lives on as open source.
3. **Architecture**: clean, senior-quality, built to last, simple to use and extend.

Unchanged: spending rules stay local (own key, own cap, ledger, init gate).
Both repos change. Work happens on branch `v2` in `fraug` and `fraug-skin`.

## The central idea

In V1 the frog is hard-coded (in `prompt.py`, `playbook.py` and `refs/`) and the source is one
Cardano policy (`nft.py` `POLICY_ID`). V2 splits that into a **character pack** (data: who the
character is, its references, prompt templates, house rules, lingo and taught collections) and
an **engine** (code: the same for every character). This repo has exactly one character, fraug,
in `character/`. A fork for another branded character (a snake, say) replaces `character/` with
its own references and rules and trains its own collections; it never edits the engine.

## Modules

| Module id | Responsibility | Depends on |
|---|---|---|
| `pack-format` | The character pack contract: manifest schema (versioned), reference images, prompt templates, house rules, lingo, examples; loader and validator. fraug's data converted into `character/`. | — |
| `sources` | Where a subject comes from, behind one interface: Cardano NFT collection (policy, fingerprint, traits; today's `nft.py` and `registry.py`) and a plain upload. Read-only, no spend. | — |
| `engine` | One pipeline for every pack: subject + pack + mode (pfp, meme) → prompt → model provider → library. Owns the budget, ledger, settings and init gate (behavior unchanged from V1). | `pack-format`, `sources` |
| `surfaces` | Thin adapters over the engine: CLI/Makefile, local page, MCP server, batch. No character or chain logic of their own. | `engine` |
| `teach` | The learning loop: review and approve, redo notes, rules report, prescreen, and turning findings into a collection's trait rules inside the pack. This is how a new collection gets taught. | `engine`, `pack-format` |
| `gallery` | Publishing approved images per pack and collection: export, fingerprint check, picks, CI rules (no deletes, replacements flagged). | `pack-format`, `sources` |
| `skill` | The chat-runnable PFP skill, generated from a pack (today's `skill_export` → `fraug-skin`): setup, usage, lingo, rules, wired to the MCP surface. | `pack-format`, `surfaces` |
| `fork-kit` | Making a fork for another character: replace `character/` from a scaffold, docs for "fork, make your character, teach a collection, publish", a template repo layout, and a conformance check that a pack works. | `pack-format`, `teach`, `skill`, `gallery` |

Build order:

```
pack-format, sources  →  engine  →  surfaces  →  teach, gallery, skill  →  fork-kit
```

Each module then gets its own spec (`spec/SPEC-<module id>.md`), written and approved in this
order. V1 behavior that a module takes over must keep working, and its tests keep passing,
unless that module's spec says otherwise.

## Assumptions (correct any of these)

1. **The engine stays Python 3.11, local-first.** The skill drives the local tool through MCP,
   with the user's own fal key. "Runs in AI chat" means Claude Code, Claude Desktop or any MCP
   client, not a hosted service.
2. **fraug's output must not regress.** The same pack inputs give the same prompts as V1. A test
   pins this before anything moves.
3. **Cardano stays the only chain in V2.** `sources` makes room for others but ships Cardano and
   uploads only.
4. **The 3,142 approved SKINs stay where CI can check them.** A move (to `gallery/<slug>/`) keeps
   every file, and CI still never allows a delete.
5. **The NFT naming rule is a pack setting**, on by default (fingerprints only, never names).
6. **No new paid calls.** Model and price stay in config; image model choice is not part of V2.

## Out of Scope (Deferred)

- Other chains (Ethereum, Solana): `sources` leaves room for them; V2 doesn't ship them.
- A hosted or web version that needs no local install: it changes the key and spending model.
- A pack registry or marketplace: forks share packs as repos for now.
- Trait-category rules (Body → costume, Head → skin, Ears → ignore): V3.
- Video or animation (the `film` extra).
- Choosing a new image model or running a bakeoff.

## Decisions (2026-12-14)

1. **Monorepo.** `fraug` holds the engine and the one character (`character/`). `fraug-skin`
   stays the generated, published skill.
2. **The harness stays "fraug".** It's the brand. A fork with another character is a new pack
   that runs on fraug, not a rename.
3. **Clean cutover.** When V2 is approved it replaces V1 completely: no compatibility shims, no
   legacy paths, and V1's history doesn't carry over. The approved images carry over as content
   (see `gallery`). `SPEC.md` (V1 baseline) is replaced by the V2 spec at cutover.
4. **Meme mode is in every pack.** It's generic code: the engine ships default meme (and refine)
   templates, filled from the pack's name and description. A pack may override them. Only the
   PFP template and the collection rules are trained per pack.
5. **One character per repo** (2026-12-14). This repo only ever does fraug, a frog-styled
   character. Growing fraug means teaching it another collection (by the `teach` pipeline or a
   PR). Another character means a fork, which replaces `character/`.
6. **The review tools write the rules** (2026-12-14). `teach` writes a collection's rules file
   directly, which adds the `tomli-w` dependency.
7. **Trait-category rules wait for V3** (2026-12-14). Rules per category (Body → costume,
   Head → skin color and texture, Ears → ignore) add complexity: the first collection has no
   categories on-chain. V2 keeps V1's dropped words and per-trait rules.
