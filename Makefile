PY := .venv/bin/python

.PHONY: setup init check-init test lint run bakeoff batch rules gallery check-gallery fingerprints skill

setup:
	python3.11 -m venv .venv
	.venv/bin/pip install -q -e '.[dev]'
	@echo "Next: make init CAP=<monthly USD cap>   (your own fal key and cap; stays on this machine)"

# Your local settings: monthly cap in data/settings.json, fal key in .env (both gitignored).
# Every paid command refuses to start until this has run. make init CAP=20 [WORKERS=4]
init:
	$(PY) -m fraug.settings init $(if $(CAP),--cap $(CAP)) $(if $(WORKERS),--workers $(WORKERS))

check-init:
	$(PY) -m fraug.settings check

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check src tests && .venv/bin/ruff format --check src tests

# Local page at http://127.0.0.1:8765 (needs make init). Paid calls happen only when you press Fraugify.
run:
	$(PY) -m fraug.server

# PAID: ask first. Runs the candidate models on samples/ -> out/bakeoff.html
bakeoff:
	$(PY) -m fraug.bakeoff $(ARGS)

# PAID: SKINs for N random NFTs without one yet; stops at your monthly cap (make init).
batch:
	$(PY) -m fraug.batch $(N) $(if $(WORKERS),--workers $(WORKERS))

# Free: what keeps getting rejected, by trait and reason -> playbook/report.md
rules:
	$(PY) -m fraug.rules_report

# Free: approved PNGs -> gallery/<fingerprint>.webp (tracked; approving on the page does this too)
gallery:
	$(PY) -m fraug.gallery export

# Free: what CI checks on every pull request
check-gallery:
	$(PY) -m fraug.gallery check

# Free: the collection's fingerprints (hashes only) -> picks/fingerprints.txt, which CI checks against
fingerprints:
	$(PY) -m fraug.gallery fingerprints

# Free: export the fraug-skin skill repo (rules come from playbook.py/prompt.py). DEST=../fraug-skin
skill:
	$(PY) -m fraug.skill_export $(or $(DEST),../fraug-skin)

# Targets that live only on this machine (not in the repo).
-include local.mk
