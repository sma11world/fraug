"""`python -m fraug.engine init|check`: your local settings (what `make init` and
`make check-init` run). A package entry point, so the engine is loaded once."""

import sys

from fraug.engine.settings import main

sys.exit(main(sys.argv[1:]))
