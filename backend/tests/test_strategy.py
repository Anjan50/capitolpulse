from datetime import date, timedelta

import numpy as np
import pytest

from capitol.engine import strategy
from capitol.engine.conviction import Buy
from capitol.engine.series import Series

DAYS = [d for i in range(900) if (d := date(2024, 1, 1) + timedelta(days=i)).weekday() < 5]


def line(daily: float) -> Series:
    px = [100 * (1 + daily) ** i for i in range(len(DAYS))]
    return Series(DAYS, px, px)


SPY = line(0.0)


def test_nothing_is_bought_until_after_the_filing_is_public():
    grid = strategy.Grid({"A": line(0)}, SPY)
    filed = DAYS[20]
    assert strategy.held([("A", filed)], grid, 20) == []
    assert strategy.held([("A", filed)], grid, 21) == [0]
    gone = next(i for i, d in enumerate(DAYS) if d > filed + strategy.HOLD)
    assert strategy.held([("A", filed)], grid, gone) == []


def test_value_matches_a_hand_calculation_with_cap_and_costs():
    # One stock is capped at 5%. It gains 10% on the last day; the fund is flat.
    n = 6
    s = Series(DAYS[:n], [100.0] * n, [100.0] * (n - 1) + [110.0])
    grid = strategy.Grid({"A": s}, Series(DAYS[:n], [100.0] * n, [100.0] * n))
    r = strategy.simulate([("A", DAYS[0] - timedelta(days=1))], grid, 0)
    cost = 1 - 0.001 * 0.10  # 5% out of the fund and 5% into the stock
    assert r["curve"][-1] == pytest.approx(cost * (0.95 + 0.05 * 1.10))


def test_empty_rule_is_the_market():
    grid = strategy.Grid({"A": line(0.01)}, line(0.0004))
    r = strategy.simulate([], grid, 0)
    assert r["curve"] == pytest.approx(np.array(line(0.0004).adj) / 100)
    assert strategy.verdict(r["curve"], np.array(line(0.0004).adj) / 100)["call"] == "Neutral"


def test_delisted_stock_stops_being_held():
    s = Series(DAYS[:30], [100.0] * 30, [100.0] * 30)
    grid = strategy.Grid({"A": s}, SPY)
    assert strategy.held([("A", DAYS[10])], grid, 31) == [0]
    assert strategy.held([("A", DAYS[10])], grid, 40) == []


def test_noise_rarely_earns_a_verdict():
    rng = np.random.default_rng(3)
    calls = [strategy.verdict(np.cumprod(1 + rng.normal(0, 0.01, 900)), np.cumprod(1 + rng.normal(0, 0.01, 900)))["call"] for _ in range(400)]
    assert sum(c != "Neutral" for c in calls) <= 12
    assert strategy.verdict(np.cumprod(1 + rng.normal(0.003, 0.004, 900)), np.ones(900))["call"] == "Bullish"


def test_sectors_count_people_not_trades():
    today = date(2026, 1, 1)
    b = lambda who, kind: Buy(who, today - timedelta(days=9), today - timedelta(days=2), kind, 1001)
    txs = {"A": [b("bulk", "Purchase")] * 50 + [b(x, "Sale") for x in "abcdefghij"], "B": [b(x, "Purchase") for x in "abcdefghij"]}
    got = {r["sector"]: r for r in strategy.sectors(txs, {"A": "Tech", "B": "Energy"}, today)}
    assert (got["Tech"]["buyers"], got["Tech"]["call"], got["Energy"]["call"]) == (1, "Bearish", "Bullish")
