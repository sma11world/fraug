# Implementation Plan: pack-format (fraug's character as data)

Source spec: `spec/SPEC-pack-format.md` (approved 2026-12-14). Branch: `v2`.
Tasks: `tasks/todo.md`.

## Overview

Move everything that makes fraug a frog (`playbook.py`, the prompt text in `prompt.py`, `refs/`,
the reference list in `config.json`) into `character/`, read through a new typed module
`fraug.character`. The prompts must stay byte-identical to V1, which a golden test recorded before
any move proves.

Baseline on `v2` before any change: `make test` gives 197 passed; `make lint` is clean.

## Architecture Decisions

- **Golden prompts are recorded first, from V1 code.** `tests/golden/prompts.json` stores
  inputs and outputs; the test compares outputs, so it survives the builders' signature change.
  The goldens are recorded once and never by the refactor itself.
- **The new loader is built before anything moves.** `fraug.character` is developed against
  test fixtures (`robot`, broken folders), so it is proven before fraug depends on it.
- **The data is converted by a script, not by hand.** A one-off script (kept in the scratchpad,
  not committed) writes fraug's TOML from the V1 constants, and an equivalence test compares the
  loaded `character/` with `playbook.py` while both exist. Typos in long rule texts can't sneak in.
- **One loaded character, one accessor.** `fraug.character.load_default()` loads `ROOT/character`
  once (cached). Callers that today take a `root` (tests, `Config.load`) get the character
  passed in, so tests keep using temporary folders.
- **Character-neutral wording that isn't the character stays in code.** The figure texts for
  `nft` and `upload` sources ("a character from an NFT collection") and the default
  meme/refine templates are engine defaults in `prompt.py`. Only the `collection` figure comes
  from `collection.toml`.
- **References move with the character.** `config.json` keeps the model, price, tries and
  quality; the reference list moves to `character.toml`; `refs/mine/` becomes
  `character/refs/mine/` (gitignored).
- **Equivalence test, then deletion.** `playbook.py` stays until every consumer reads the
  character (Task 9); then it and the equivalence test are deleted together. No shims stay.
- **One commit per task on `v2`**, message referencing the spec, after `make lint test` passes.

## Dependency Graph

```
T1 goldens ─────────────────────────────┐
T2 loader ── T3 validation ── T4 save    │
      │                                  │
      └── T5 fraug data in character/ ───┤
                 │                       │
                 ├── T6 prompt.py reads character  (goldens must hold)
                 ├── T7 references from character
                 └── T8 consumers (prescreen, server, batch, rules_report)
                          │
                          └── T9 skill_export + delete playbook.py
                                   │
                                   └── T10 no character in code (+ mcp_server text, make target)
```

T6, T7 and T8 each depend only on T5 and can be done in any order; they're kept sequential
because they share `generate.py` and `server.py`.

## Task List

### Phase 1: Foundation (no behavior change)
- [x] T1: Record V1 golden prompts
- [x] T2: `fraug.character` loader and the `robot` fixture
- [x] T3: Validation rules, broken fixtures and the `check` command
- [x] T4: `save_collection` with `tomli-w`

### Checkpoint 1
- [x] `make lint test` green (197 + new tests); nothing in the app changed yet

### Phase 2: fraug becomes data
- [x] T5: Write fraug's `character/` and prove it equals V1
- [x] T6: Prompt builders read the character (goldens byte-identical)
- [x] T7: References come from the character

### Checkpoint 2
- [x] Every golden prompt is byte-identical; `make check-character` OK
- [x] `make run` starts and the page loads (no paid click); `make check-init` unchanged (checked after `make init`)

### Phase 3: playbook.py goes
- [x] T8: Consumers read the character
- [x] T9: Skill export from the character; delete `playbook.py`
- [x] T10: No character text in code

### Checkpoint 3: Complete
- [x] Every success criterion in `spec/SPEC-pack-format.md` is checked
- [x] `make skill` output diffed against an export from before the change: only the 'Generated from' line differs
- [x] Owner review before the next module spec (`sources`)

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| TOML line folding changes whitespace (`\` trims the next line's leading spaces; the space before it must stay) | High: changes prompts silently | Data written by script; equivalence test (T5) and goldens (T6) compare byte for byte |
| The golden set misses a code path | Med | T1 lists the cases from the spec and adds one per branch in `build_mutation_prompt` and `build_prompt` (sources, chosen, note, reference counts, Rat seeds, dropped) |
| Tests build temporary `refs/` and `config.json` with `references` (test_generate, test_server, test_mcp_server, test_registry) | Med: many test edits in T7 | T7 adds one shared `conftest` fixture for a temporary character; the test edits are only setup |
| `mcp_server.py` tool text says "a clay frog species" and "more frog" | Low | T10 builds it from `character.toml` (see Open Questions) |
| `static/index.html`, `traits.html` still say frog (33 places) | Low | Outside this spec (only `.py` is checked); belongs to `surfaces` |
| The exported skill's `rules.md` says "Generated from src/fraug/playbook.py" | Low | T9 changes that line to `character/`; the rest of the export stays identical (diffed at Checkpoint 3) |

## Decisions

- **MCP example note (T10), owner 2026-12-14:** the example is just "more frog" (the "no hood"
  part is dropped). Since frog wording can't live in code, it's one optional key in
  `character.toml`: `note_example = "more frog"`. The MCP description is built from `name` and
  `description`.

Status: approved 2026-12-14.
