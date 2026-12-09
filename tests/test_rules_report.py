from datetime import date

from conftest import png_bytes

from fraug.library import Library
from fraug.rules_report import build


def test_report_counts_retries_and_reasons_by_trait(tmp_path):
    library = Library(tmp_path)
    for n, traits in enumerate([["Kong"], ["Kong"], ["Dino"]]):
        item = library.add_nft(
            png_bytes(),
            fingerprint=f"asset1fake{n}",
            unit="u",
            traits=traits,
            today=date(2026, 12, 1),
        )
        library.run_dir(item, 1).mkdir(parents=True)
        if traits == ["Kong"]:
            library.record_reject(item, ["muzzle"])
            library.run_dir(item, 2).mkdir(parents=True)
    report = build(library, min_seen=1)
    assert "| Kong | 100% | 2 | muzzle (2) |" in report
    assert "- muzzle: 2" in report
    assert "**Kong**: mostly *muzzle* (2×)" in report
