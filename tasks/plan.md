# Plan: V2 launch

Status: approved 2026-12-15, with every recommendation. Every module in `spec/capability-map.md` is implemented and accepted.

## Goal

V2 is what people get: `main` of `sma11world/fraug` and of `sma11world/fraug-skin`, both public.
It's a clean cutover, and it can be undone with one pull request.

## What was checked (2026-12-15, read-only)

| Fact | So |
|---|---|
| The 108 working commits weren't made with GitHub's private address, as `main`'s are | They stay on the owner's computer. GitHub keeps a pull request's commits even after the branch is deleted |
| Both repos only allow squash merges, so `main` gets one commit either way | The launch is one commit. Nothing on `main` is lost by leaving the 108 at home |
| No API keys or local files (`.env`, `data/`, `library/`) were found in the new history | Checked again on the exact commit that gets pushed |
| fraug's `main` needs the CI job `check` to pass; fraug-skin has no CI | fraug's pull request is V2's first run on Linux |
| `main` hasn't moved, there are no open pull requests or issues, and no forks | No conflicts, and no one else's work to move over |
| `check-gallery --against origin/main`: 0 lost, 0 replaced | All 3,142 SKINs only move folder |
| V1's gallery check says OK when compared with V2 | Undoing the launch passes its own check |
| The guide's `git clone --depth 1` is enough to make a project | The guide works once `main` is V2 |

## Decisions (approved)

1. **One launch commit, with the 108 kept on this computer.** Recommended. The other way is to
   rewrite the email in all 108 and push them to a branch. That publishes the step-by-step history,
   but `main` still gets one commit. The specs and task notes are public either way.
2. **Version 2.0.0, with tags `v1` and `v2.0.0` and a short GitHub release.** Recommended: `v1` gives
   an easy way back.
3. **New repo descriptions** (they say "clay-frog SKINs" and "review and contribute" today):
   - fraug: "Make any character into profile pictures and memes, from a chat or a local page. Home of
     fraug, the clay frog, and its gallery."
   - fraug-skin: "A Claude skill that turns any picture, NFT or meme into a fraug, a handmade clay frog."

## Order

```
T1 get ready (local) → T2 rehearse (local) → CP1
  → T3 fraug pull request → T4 merge fraug → T5 merge fraug-skin → T6 try it as a stranger → CP2
```

fraug goes first because the new skill needs V2's commands. The two merges follow each other
directly: in between, the old skill points at a tool that has changed.

Approving this plan covers T1 to T3: local work, then pushing one branch and opening one pull
request. **The merges, tags, release and descriptions (T4, T5) wait for a second yes**, once CI has
passed.

## Undo

- **Before T4:** close the pull request. Nothing has changed for anyone.
- **After T4 or T5:** GitHub's **Revert** button on the merged pull request, in both repos, fraug-skin
  first. It's one commit in each, and the SKINs move back to their old folder.
- **Undo if:** a new clone can't set up or start, a SKIN is missing, anything private is public, or a
  paid run can get past the cap. Smaller problems get a fix on top.
- Anything private that was pushed counts as public even after an undo. That's why T2 checks the exact
  commit first.

## Risks

| Risk | Handled by |
|---|---|
| The private email gets out | New commits with GitHub's private address; T2 checks author, committer and contents |
| Linux behaves differently from this Mac | CI on the pull request, before anyone gets it |
| Chat apps set up with `python -m fraug.mcp_server` stop working | The README says which line to change; also in the release notes |
| Someone has the old skill | `git pull` in its folder; in the release notes |

## Not part of the launch

- Paid checks. The starter prompt hasn't been tried on the real model (about $0.16), and needs its
  own yes.
- The profile picture waiting in REVIEW: approving it is the owner's choice, and can be a later pull
  request.
- The V3 idea (rules by trait category).
