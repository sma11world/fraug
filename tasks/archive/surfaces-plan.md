# Implementation Plan: surfaces (thin page, chat and command lines over one Studio)

Source spec: `spec/SPEC-surfaces.md` (approved 2026-12-15, all recommendations taken).
Branch: `v2`. Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

Give every user action one home (`Studio`), move the review methods out of the page unchanged
(`Desk`), and leave the page, the chat tools, batch and bake-off as translators. Every word and
colour about the character comes from `character/`. Chat gains other NFTs and pictures, and
everything runs through one stable command, `python -m fraug <command>`.

Baseline on `v2` (`d7dfeb8` + this plan): `make lint` clean, 271 passed, goldens byte-identical.
The three redo-prompt views saved before the engine module are still the reference.

## Architecture Decisions

- **Data first.** The pack gains its new keys (reason labels, quick notes, `plain`, `accent`,
  `home`) before any surface reads them, and fraug's values are copied verbatim from what the
  page and chat show today. A test compares them with the current HTML/chat text, so moving the
  words can't change them.
- **The stable command comes early (T2).** `python -m fraug <command>` dispatches to the current
  modules first; later moves then change one table in `fraug/__main__.py`, and the Makefile is
  edited once.
- **Move, then extract.** T3 only moves files into `src/fraug/surfaces/` (history follows).
  T4/T5 then pull `Studio` and `Desk` out of `App`, each with the page tests unchanged as proof.
- **`App` and `Tools` keep their constructors** (as in the engine module), so `test_server`
  (44 tests) and `test_mcp_server` pass without edits through T5; T6 adds chat tests and only
  adds to the fixtures.
- **Errors are mapped once per surface.** `Studio` raises `NotFound`, `ValueError`, `Locked`,
  `CapReached`, `ModelFailed`, `ChainUnreachable`; `page.STATUS` and `mcp` each have one table.
  The current texts and codes are the spec for those tables.
- **The page HTML changes only where it read fraug text.** Chips, quick notes, the placeholder,
  the "plain" words and the colour are filled from `/api/state.character`; no layout changes.

## Task List

### Phase 1: Data and entry point
- [x] T1: pack gains reason labels (`[reasons]` tables), `[[quick_notes]]`, `plain`, `accent`, `home`
- [x] T2: `python -m fraug <command>` and the `fraug` script; Makefile and README use them

### Checkpoint 1
- [x] `make lint test`, goldens; `make check-character` OK for fraug and robot
- [x] Every Makefile target's module imports; `fraug --help` lists the commands

### Phase 2: One Studio, one Desk, a thin page
- [x] T3: `src/fraug/surfaces/` (moves only): page, mcp, batch, bakeoff, static
- [x] T4: `Studio`: every user action, with its errors; `App` and MCP `Tools` delegate to it
- [x] T5: `Desk`: the review methods, unchanged; `page.py` is routing, checks and one status table

### Checkpoint 2
- [x] Page and MCP tests unchanged and passing; real page loads, prompt views equal the baseline, $0.00
- [x] Review with owner (approved 2026-12-15)

### Phase 3: Surfaces speak for the character
- [x] T6: chat on `Studio` only: other NFTs, `image_path`, character words, no roadmap line
- [x] T7: the page reads its words and colour from `/api/state.character`; static HTML in the no-character test
- [x] T8: boundary tests; batch's pilot reads traits through `sources`; README

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-surfaces.md` checked
- [x] Real run: page looks and reads as before, prompt views equal the baseline, `fraug mcp` answers a real handshake and `init`, $0.00; no paid click
- [x] Owner review (approved 2026-12-15); then the next module specs: `teach`, `gallery`, `skill`

## Dependency graph

```
T1 (pack keys) ──────────────────────────────┐
T2 (python -m fraug) ─→ T3 (moves) ─→ T4 (Studio) ─→ T5 (Desk, thin page)
                                                        │
                              ┌─────────────────────────┼──────────────┐
                              ▼                         ▼              ▼
                     T6 (chat on Studio) ←─ T1   T7 (page words) ←─ T1   T8 (boundaries, docs)
```

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| A page answer or error text changes while extracting `Studio`/`Desk` | High | `test_server` and `test_page` unchanged through T5; one status table built from today's codes |
| A word on the page or in chat changes while moving it to `character/` | Med | T1 copies verbatim and a test compares pack values with today's HTML and chat strings before T7 removes them |
| Chat users' setups break (`fraug.mcp_server` → `fraug mcp`) | Med | Owner decision 5; README and `init` say what to change; the old module path is gone by design (clean cutover) |
| New chat paths (other NFTs, `image_path`) open a way to spend more or read arbitrary files | Med | Same 1-picture cost and cap; `image_path` keeps today's checks (image suffix, exists, ≤20 MB); tests for each refusal |
| The page breaks in a browser in a way tests don't see (JS filling chips) | Med | `test_page` checks the HTML; Checkpoint 2 and 3 load the real page and fetch `/api/state`; owner looks at it |
| Packaging misses the moved `static/` | Low | `package-data` updated in T3; a test loads the page from the installed package resources |

## Open Questions

None. All five decisions are in the spec.
