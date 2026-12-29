from datetime import datetime

import pytest

from fraug.engine.budget import Spend, check_cap, read_spend, record

NOV = datetime(2026, 11, 25, 9, 0)
DEC_1 = datetime(2026, 12, 1, 0, 0)


def spend_of(ledger, now=NOV, cap=20.0):
    return read_spend(ledger, cap_usd=cap, now=now)


def test_missing_ledger_means_nothing_spent(tmp_path):
    spend = spend_of(tmp_path / "data" / "ledger.jsonl")
    assert spend == Spend(month="2026-11", spent_usd=0.0, cap_usd=20.0)
    assert spend.left_usd == 20.0


def test_recorded_costs_add_up_and_survive_a_reread(tmp_path):
    ledger = tmp_path / "data" / "ledger.jsonl"
    record(ledger, now=NOV, model="m", images=3, cost_usd=0.3, meme_id="a")
    record(ledger, now=NOV, model="m", images=2, cost_usd=0.2, meme_id="a")
    assert spend_of(ledger).spent_usd == pytest.approx(0.5)
    assert spend_of(ledger).spent_usd == pytest.approx(0.5)


def test_last_month_does_not_count(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    record(ledger, now=NOV, model="m", images=3, cost_usd=19.0)
    spend = spend_of(ledger, now=DEC_1)
    assert spend.month == "2026-12"
    assert spend.spent_usd == 0.0


def test_run_that_crosses_the_cap_is_refused_with_whats_left():
    reason = check_cap(Spend("2026-11", spent_usd=19.8, cap_usd=20.0), run_cost_usd=0.3)
    assert reason is not None
    assert "$0.20 left" in reason


def test_run_that_exactly_reaches_the_cap_is_allowed(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    for _ in range(197):  # 197 x 0.10 = 19.70, float sums drift
        record(ledger, now=NOV, model="m", images=1, cost_usd=0.1)
    assert check_cap(spend_of(ledger), run_cost_usd=0.3) is None


def test_left_never_goes_negative():
    assert Spend("2026-11", spent_usd=25.0, cap_usd=20.0).left_usd == 0.0


def test_corrupt_ledger_line_is_an_error_not_a_free_pass(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    record(ledger, now=NOV, model="m", images=1, cost_usd=0.1)
    with ledger.open("a") as f:
        f.write("not json\n")
    with pytest.raises(ValueError, match="line 2"):
        spend_of(ledger)


def test_balance_is_the_entered_amount_minus_spend_logged_since(tmp_path):
    from fraug.engine.budget import estimated_balance, save_balance

    ledger, balance = tmp_path / "ledger.jsonl", tmp_path / "balance.json"
    assert estimated_balance(balance, ledger) is None
    record(ledger, now=datetime(2026, 11, 25, 9), model="m", images=3, cost_usd=5.0)
    save_balance(balance, usd=24.51, now=datetime(2026, 11, 25, 10))
    record(ledger, now=datetime(2026, 11, 25, 11), model="m", images=3, cost_usd=0.21)
    est = estimated_balance(balance, ledger)
    assert est["usd"] == pytest.approx(24.30) and est["entered_usd"] == 24.51
