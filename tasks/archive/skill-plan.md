# Implementation Plan: skill (a picture from a chat, for any character)

Source spec: `spec/SPEC-skill.md` (approved 2026-12-15, all recommendations taken).
Branch: `v2`. Tasks: `tasks/todo.md`. Previous plans: `tasks/archive/`.

## Overview

Fix the chat tools first, because they cost people money today. Then move fraug's own skill words
into `character/`, build the new skill beside the old exporter, and switch over once the new one
is complete and tested. Last, use it for real in Claude Code with a fake model.

Baseline on `v2` (`6a3151b` + this plan): `make lint` clean, 413 passed, `gallery OK`, goldens
byte-identical.

## Architecture Decisions

- **`Studio` finds the shared SKIN.** Chat may not import `desk.py` (a boundary test), and the page
  already has this logic there. `gallery_for` and the lookup move down to `studio.py`, and both
  use them. The gallery still comes from the library's parent folder, never from the loaded
  character, so tests can't reach the real one.
- **Free first.** `make_skin` checks for your approved try, then the shared SKIN, before it looks
  at anything that costs money.
- **The shared look is converted to PNG in memory or a temporary file**, never by touching the
  gallery. The run folder keeps a copy as it does for every look, so the record is complete.
- **Build, then write.** `build(character)` returns every file as bytes and touches no disk.
  `write` and `--check` work from that one result, so they can't disagree.
- **The old exporter stays until the new one is complete (T6).** Every commit can export a skill.
- **Tests read the built skill, not the templates.** Commands are checked against `COMMANDS` and
  the Makefile, tools against `tool_list`, paths against the repo. The lists are never copied.
- **The robot is the leak test.** The words it may not contain come from fraug's own pack (its
  name is allowed, as the harness) plus "frog" and "clay", as in the code test.
- **Rule text is copied, never rewritten.** `rules.md` is made from `rules.toml` and
  `collection.toml`. The history moves with `git mv`; only its line naming the removed
  `playbook.py` is corrected.

## Task List

### Phase 1: Chat, and the character's own words
- [x] T1: chat uses the shared SKIN
- [x] T2: `[skill]` and `character/skill/`

### Checkpoint 1
- [x] Lint, tests, goldens; the spec's chat table has a test per row; the old export is unchanged except for moved text
- [x] Review with owner (accepted 2026-12-15)

### Phase 2: The new text
- [x] T3: the `skill` package: build, rules, lingo and reviewing
- [x] T4: `SKILL.md` and setup, with the tests that keep them true
- [x] T5: README and contributing; nothing of fraug in the robot's skill

### Checkpoint 2
- [x] Lint, tests; fraug's and the robot's skill built into temporary folders and read through
- [x] Review the text with owner (accepted 2026-12-15)

### Phase 3: Switch over
- [x] T6: export safely, `--check`, and the old exporter goes
- [x] T7: boundaries, the repo README and the last sweep
- [x] T8: use it in Claude Code; export `fraug-skin`

### Checkpoint 3
- [x] Every success criterion in `spec/SPEC-skill.md` checked; $0.00 spent
- [x] Owner review (accepted 2026-12-15); then the `fork-kit` spec, the last module

## Dependency graph

```
T1 ─────────────→ T4
T2 ──→ T3 ──→ T4 ──→ T5 ──→ T6 ──→ T7 ──→ T8
```

One branch, in order, one commit each.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Chat returns a shared SKIN when the person wanted a new one | Medium | The answer says it came from the gallery and how to pay for another |
| The wrong collection's gallery is used | Medium | Found by the NFT's own policy; tested with two collections |
| An export deletes someone's files | High | Writes only into an empty folder or a skill of the same name; tests for every refusal; `.git` and licenses never touched |
| The shorter `SKILL.md` drops something Claude needs | High | T8 runs real requests in Claude Code; every section of today's file is mapped to its new place in T5 |
| Asking rules get weaker when the text is cut | High | The rule is at the top of `SKILL.md`; a test requires it, "never approve" and the key rule |
| The hand check uses the real key, or the owner's settings | High | Temporary copy with no `.env`, a fake model, and its own skill folder and chat config; nothing in `~/.claude/` |

## Not in this plan

Pushing `fraug` or `fraug-skin`, installing the skill in the owner's own Claude, and any paid
picture.

## Open Questions

None. The four decisions are in the spec.
