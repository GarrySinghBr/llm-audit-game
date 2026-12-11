import pytest

from auditgame.harness.cost import BudgetExceeded, CostTracker, Price
from auditgame.harness.providers.base import Completion


def test_price_includes_cache_tokens():
    p = Price(input=2.0, output=10.0, cache_read=0.1)
    c = Completion(text="", input_tokens=1_000_000, output_tokens=100_000, cache_read_tokens=1_000_000,
                   cache_write_tokens=1_000_000)
    assert p.cost(c) == pytest.approx(2.0 + 1.0 + 0.1 + 2.5)


def test_reservations_keep_spending_under_budget():
    t = CostTracker(budget_usd=1.0)
    r1 = t.reserve(0.6)
    with pytest.raises(BudgetExceeded):
        t.reserve(0.5)  # 0.6 reserved + 0.5 > 1.0
    t.settle(r1, Completion(text="", input_tokens=100_000), Price(1.0, 1.0))  # actual cost 0.1
    t.reserve(0.5)  # now fits: 0.1 spent + 0.5
    assert t.snapshot()["spent_usd"] == pytest.approx(0.1)


def test_failed_request_releases_reservation():
    t = CostTracker(budget_usd=1.0)
    r = t.reserve(0.9)
    t.settle(r, None, Price(1.0, 1.0))
    assert t.reserve(0.9) == 0.9
