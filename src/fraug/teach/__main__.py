"""fraug teach: what Claude uses to study a trait and propose a rule. Free and offline.

    fraug teach list [--all]                       traits that need a rule (JSON lines)
    fraug teach show TRAIT                         its record, rule, guide and pictures
    fraug teach propose TRAIT --text … [--why …]   a rule for a person to save on /teach
    fraug rules                                    the report -> playbook/report.md

There is no command that saves a rule: a person does that on the page.
"""

import argparse
import json
import sys
from pathlib import Path

from fraug.sources.registry import active
from fraug.surfaces.studio import Studio
from fraug.teach import Teach
from fraug.teach.evidence import TraitRecord, report

ROOT = Path(__file__).resolve().parents[3]


def line(record: TraitRecord) -> dict:
    return {
        "trait": record.trait,
        "needs_rule": record.candidate,
        "judged": record.judged,
        "failed": record.failed,
        "waiting": record.waiting,
        "collection_rate": round(record.collection_rate, 3),
        "reasons": dict(record.reasons),
        "has_rule": bool(record.rule),
    }


def full(teach: Teach, trait: str) -> dict:
    record = teach.record(trait)
    words = teach.guide().get(trait, {})
    proposed = teach.proposals().get(trait)
    return {
        **line(record),
        "rule": record.rule,
        "notes": list(record.notes),
        "good": words.get("good", ""),
        "bad": words.get("bad", ""),
        "references": [str(p) for p in teach.reference_pictures(trait).values() if p],
        "rejected": [str(p) for p in record.rejected],
        "approved": [str(p) for p in record.approved],
        "proposal": proposed and {"text": proposed.text, "why": proposed.why},
    }


def main(argv: list[str] | None = None, *, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="traits that need a rule (JSON lines)")
    listing.add_argument("--all", action="store_true", help="every trait, not only those")
    show = sub.add_parser("show", help="one trait's record, rule, guide and pictures")
    show.add_argument("trait")
    propose = sub.add_parser("propose", help="suggest a rule; a person saves it on the page")
    propose.add_argument("trait")
    propose.add_argument("--text", required=True, help="the rule")
    propose.add_argument("--why", default="", help="what you saw, for the person deciding")
    sub.add_parser("report", help="the report `fraug rules` writes to playbook/report.md")
    args = parser.parse_args(argv)

    try:
        slug = active(root).slug  # first: without a collection there is nothing to teach
        teach = Teach(Studio.offline(root), slug=slug)
        if args.command == "list":
            found = [r for r in teach.records() if args.all or r.candidate]
            for record in found:
                print(json.dumps(line(record), ensure_ascii=False))
            print(f"# {len(found)} trait(s) in {teach.slug}", file=sys.stderr)
        elif args.command == "show":
            print(json.dumps(full(teach, args.trait), indent=1, ensure_ascii=False))
        elif args.command == "propose":
            teach.propose(args.trait, args.text, args.why)
            print(f"Proposed for {args.trait}. A person saves it on the page: /teach")
        else:
            out = root / "playbook" / "report.md"
            out.parent.mkdir(exist_ok=True)
            out.write_text(report(teach.records(), teach.slug))
            print(out)
    except ValueError as error:
        print(f"fraug teach: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
