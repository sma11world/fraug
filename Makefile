PY := .venv/bin/python

.PHONY: setup init check-init check-character add-collection use-collection collections test lint run mcp bakeoff batch rules prescreen prescreen-score gallery check-gallery fingerprints skill new-character test-kit

setup:
	python3.11 -m venv .venv
	.venv/bin/pip install -q -e '.[dev]'
	@echo "Next: make init CAP=<monthly USD cap>   (your own fal key and cap; stays on this machine)"

# Your local settings: monthly cap in data/settings.json, fal key in .env (both gitignored).
# Every paid command refuses to start until this has run. make init CAP=20 [WORKERS=4]
init:
	$(PY) -m fraug init $(if $(CAP),--cap $(CAP)) $(if $(WORKERS),--workers $(WORKERS))

check-init:
	$(PY) -m fraug check-init

# Free: say what is wrong with character/ (or DIR=<folder>), or that it is OK
check-character:
	$(PY) -m fraug check-character $(or $(DIR),character)

# Free, read-only chain lookup: add an NFT collection, step by step (asks only for the policy ID).
# Scripted: make add-collection POLICY=<hex> YES=1 [ACTIVATE=1]
add-collection:
	$(PY) -m fraug add-collection $(if $(POLICY),--policy $(POLICY)) $(if $(YES),--yes) $(if $(ACTIVATE),--activate)

# Which collection the page, batch and chat tools work on
use-collection:
	$(PY) -m fraug use-collection $(SLUG)

collections:
	$(PY) -m fraug collections

test:
	.venv/bin/pytest -q

# Free: two new projects (with and without a collection) pass their own tests. Run it after
# changing src/fraug/kit/, tests/ or docs/; CI does.
test-kit:
	$(PY) tests/kit/two_projects.py

lint:
	.venv/bin/ruff check src tests character && .venv/bin/ruff format --check src tests character

# Local page at http://127.0.0.1:8765 (needs make init). Paid calls happen only when you press Fraugify.
run:
	$(PY) -m fraug run

# fraug for chat apps (Claude Desktop, Claude Code, any MCP client) on stdio; see docs/chat.md.
mcp:
	$(PY) -m fraug mcp

# PAID: ask first. Runs the candidate models on samples/ -> out/bakeoff.html
bakeoff:
	$(PY) -m fraug bakeoff $(ARGS)

# PAID: SKINs for N random NFTs without one yet; stops at your monthly cap (make init).
batch:
	$(PY) -m fraug batch $(N) $(if $(WORKERS),--workers $(WORKERS))

# Free: what keeps getting rejected, by trait and reason -> playbook/report.md
rules:
	$(PY) -m fraug rules

# Free: SKINs waiting for review that Claude hasn't looked at (JSON lines)
prescreen:
	$(PY) -m fraug prescreen list --limit $(or $(N),20)

# Free: how often Claude's first look agreed with the people who reviewed
prescreen-score:
	$(PY) -m fraug prescreen score

# Free: share approved SKINs the gallery doesn't have (approving on the page does this too)
gallery:
	$(PY) -m fraug gallery

# Free: what CI checks on every pull request
check-gallery:
	$(PY) -m fraug check-gallery

# Free: the collection's fingerprints (hashes only) -> its picks/fingerprints.txt, which CI checks
fingerprints:
	$(PY) -m fraug fingerprints

# Free: write the chat skill made from character/ to DEST (default ../<its name>). CHECK=1 only
# says whether it's up to date.
skill:
	$(PY) -m fraug skill $(if $(CHECK),--check) $(DEST)

# Free: a new project for a character of your own, in a new folder (asks five questions)
new-character:
	$(PY) -m fraug new-character $(or $(DIR),$(error Say where: make new-character DIR=../robo))

# Targets that live only on this machine (not in the repo).
-include local.mk
