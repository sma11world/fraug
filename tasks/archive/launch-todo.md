# Tasks: V2 launch

Plan: `launch-plan.md`. Nothing here costs money.

## Task 1: Get both repos ready (local)

**Acceptance criteria:**
- [x] Both repos commit with GitHub's private address from now on (set in these two repos only)
- [x] `SPEC.md` describes V2 as built; `capability-map.md` says every module is implemented
- [x] Version is 2.0.0 in `pyproject.toml`; release notes written in `launch-release-notes.md`: what's
      new, what V1 users must change, how to go back
- [x] This plan's notes hold nothing that shouldn't be public

**Verification:** `make lint test test-kit check-gallery`; `make skill CHECK=1`
**Dependencies:** none. **Scope:** S

## Task 2: Build the launch commits and rehearse (local)

**Acceptance criteria:**
- [x] Branch `launch` in each repo: one commit on top of `origin/main`, its files identical to `v2`
- [x] Neither commit holds the private email, a key, a home folder path, or a file git should ignore
- [x] A new clone of fraug's `launch` sets up and passes CI's steps, including `--against origin/main`
- [x] Undo rehearsed: reverting the commit gives exactly today's `main`
- [x] `v2` saved to a backup file outside the repo folder, and the backup opens

**Verification:** `git diff v2 launch` is empty; scan of `origin/main..launch`
**Dependencies:** T1. **Scope:** S

## Checkpoint 1

- [x] All of the above, or stop and report

**Notes:** one commit per repo; nothing private found in either (the only `FAL_KEY` values are placeholders and
fake ones in tests); 3,153 pictures carry no metadata; reverting gives exactly V1's files.

## Task 3: fraug's pull request

**Acceptance criteria:**
- [x] Only `launch` is pushed, and the pull request is opened with the release notes as its text
- [x] CI's `check` passes on Linux. A fix goes on `v2` too, and is scanned before it's pushed
- [x] The README, guides and links read correctly on GitHub

**Verification:** the pull request page
**Dependencies:** CP1. **Scope:** S

**Notes:** pull request #1. CI's first run failed on one test that assumed it isn't running on GitHub; fixed, and
the second run passed every step.

## Owner's yes: merge both, tag, release, change the descriptions

- [x] Review with owner

## Task 4: fraug goes live

**Acceptance criteria:**
- [x] Squash-merged; CI passes on `main`; `main`'s files are identical to `launch`
- [x] The commit on `main` shows GitHub's private address
- [x] Tags `v1` (`85b20ec`) and `v2.0.0`, the release, and the new description are up

**Dependencies:** the owner's yes. **Scope:** S

## Task 5: fraug-skin goes live, right after

**Acceptance criteria:**
- [x] `launch` pushed, pull request opened and squash-merged; tags and description as decided
- [x] `make skill CHECK=1` from fraug's `main` finds nothing out of date

**Dependencies:** T4. **Scope:** S

## Task 6: Try it as a stranger

From GitHub, in temporary folders, without a key:

**Acceptance criteria:**
- [x] The skill's install line works, and Claude finds the tool and explains setup
- [x] fraug: clone, `make setup`, the page opens with all 3,142 SKINs; paid actions refuse without setup
- [x] The guide's step 1 makes a project, its tests pass, and `fraug update` works against GitHub
- [x] Every link in both READMEs and the guides opens

**Dependencies:** T5. **Scope:** M

## Checkpoint 2

- [x] T6 all works, or it's undone or fixed, and reported
- [x] This computer's `main` is V2, and `v2` is kept locally
- [x] Owner review; archive this plan

**Notes:** fraug #1 and fraug-skin #1 merged 2026-12-15; CI passed on fraug's `main`. Tried from GitHub without a key:
setup, tests, refusals, the page with every SKIN, a new project, an update, and the skill in a real Claude chat.
$0.00 spent.
