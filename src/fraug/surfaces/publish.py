"""fraug gallery: share every SKIN approved in library/ that its gallery doesn't have yet.

Approving on the page already does this; run it to finish a publish that was interrupted, or
after git threw the files away. It never replaces a SKIN made elsewhere. Free and offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fraug.surfaces.desk import Desk
from fraug.surfaces.studio import Studio

ROOT = Path(__file__).resolve().parents[3]


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.parse_args(argv)
    published, elsewhere = Desk(Studio.offline(root)).publish_approved()
    for fingerprint in elsewhere:
        print(f"{fingerprint}: left alone; the gallery's was made elsewhere")
    print(f"{len(published)} published, {len(elsewhere)} left alone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
