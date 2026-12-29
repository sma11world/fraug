from test_teach import Shop

from fraug.teach.evidence import records, report


def test_report_counts_retries_and_reasons_by_trait(tmp_path, tmp_character):
    shop = Shop(tmp_path, tmp_character)
    for _ in range(5):
        shop.reject(shop.skin("Claw"), ["rust"])
    for _ in range(5):
        shop.approve(shop.skin("Wheels"))
    slug = shop.character.default_collection
    text = report(records(shop.library, shop.character, slug), slug)
    assert "**50%** of first tries failed" in text
    assert "- **Claw**: 5 of 5 failed; rust (5)" in text
    assert "| Claw | 100% | 5 | no | rust (5) |" in text
    assert "| Wheels | 0% | 5 | no | — |" in text


def test_an_empty_library_makes_a_report_too(tmp_path, tmp_character):
    shop = Shop(tmp_path, tmp_character)
    slug = shop.character.default_collection
    assert "- None." in report(records(shop.library, shop.character, slug), slug)
