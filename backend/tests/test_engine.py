from datetime import date, timedelta

import numpy as np
import pytest

from capitol.compute import current_rows, growth_during
from capitol.engine import conviction, macro
from capitol.engine.fifo import Tx, match_fifo, measure
from capitol.engine.series import Series

D0 = date(2025, 1, 6)


def series(prices, start=D0):
    days = [d for i in range(len(prices) * 2) if (d := start + timedelta(days=i)).weekday() < 5][: len(prices)]
    return Series(days, list(prices), list(prices))


def tx(i, kind, day, lo=1000, hi=3000, account=None, filed=10, **kw):
    d = D0 + timedelta(days=day)
    return Tx(**{"id": i, "filer_id": "a", "ticker": "X", "owner": "Self", "account": account, "kind": kind, "day": d,
                 "filed": d + timedelta(days=filed), "amount_min": lo, "amount_max": hi, **kw})


flat = lambda *_: 100.0


def test_partial_sale_takes_oldest_shares_first():
    m, _ = match_fifo([tx(1, "Purchase", 0), tx(2, "Purchase", 5), tx(3, "Sale Partial", 20, 2000, 4000)], flat)
    closed = [(x.buy.id, round(x.shares, 6)) for x in m if x.sell]
    assert closed == [(1, 20), (2, 10)]
    assert [(x.buy.id, round(x.shares, 6), round(x.cost, 6)) for x in m if not x.sell] == [(2, 10, 1000)]


def test_full_sale_closes_everything_even_if_the_range_is_smaller():
    m, _ = match_fifo([tx(1, "Purchase", 0, 50000, 100000), tx(2, "Sale", 9)], flat)
    assert len(m) == 1 and m[0].sell.id == 2


def test_sale_uses_the_named_account():
    m, _ = match_fifo([tx(1, "Purchase", 0, account="A"), tx(2, "Purchase", 1, account="B"), tx(3, "Sale", 9, account="B")], flat)
    assert {x.buy.id: bool(x.sell) for x in m} == {1: False, 2: True}


def test_sale_never_matches_a_later_purchase_or_another_owner():
    m, un = match_fifo([tx(1, "Sale", 0), tx(2, "Purchase", 5), tx(3, "Purchase", 1, owner="Spouse"), tx(4, "Sale", 9)], flat)
    assert [t.id for t in un] == [1]
    assert {x.buy.id: x.sell.id if x.sell else None for x in m} == {2: 4, 3: None}


def test_shares_are_conserved():
    rng = np.random.default_rng(3)
    txs = [tx(i, str(rng.choice(["Purchase", "Sale Partial"])), int(rng.integers(0, 300)), *sorted(map(int, rng.integers(1000, 90000, 2)))) for i in range(200)]
    m, _ = match_fifo(txs, flat)
    bought = sum(t.midpoint / 100 for t in txs if t.kind == "Purchase")
    assert sum(x.shares for x in m) == pytest.approx(bought)
    assert all(x.sell is None or x.sell.day >= x.buy.day for x in m)


def test_actionable_return_starts_after_the_filing():
    stock, spy = series([100, 110, 120, 130, 140, 150]), series([100, 100, 100, 100, 100, 110])
    buy = tx(1, "Purchase", 0, filed=1)  # filed on day 1, so the first public close is day 2
    m, _ = match_fifo([buy, tx(2, "Sale", 4)], flat)
    r = measure(m[0], stock, spy, D0 + timedelta(days=9))
    assert (r["return_pct"], r["alpha_pct"], r["holding_days"]) == (40.0, 40.0, 4)
    assert r["actionable_return_pct"] == round((140 / 120 - 1) * 100, 3)


def test_sold_before_public_has_no_actionable_return():
    m, _ = match_fifo([tx(1, "Purchase", 0, filed=8), tx(2, "Sale", 2)], flat)
    r = measure(m[0], series(range(100, 120)), series([100] * 20), D0 + timedelta(days=20))
    assert r["return_pct"] is not None and r["actionable_return_pct"] is None


def test_macro_anchors_and_missing_data():
    vix = next(r for r in macro.READINGS if r.key == "vix")
    assert macro.score_reading(vix, 12) == 100 and macro.score_reading(vix, 60) == 0
    raw = {r.key: r.bullish for r in macro.READINGS}
    assert macro.score(raw) == 100
    assert macro.score({k: v if i < 3 else None for i, (k, v) in enumerate(raw.items())}) is None


def context(**kw):
    return conviction.Context(**{"txs": {}, "closed": {}, "overlap": {}, "revenue": {}, "macro": macro.Points([]), **kw})


def buy(f, day, filed, kind="Purchase"):
    return conviction.Buy(f, D0 + timedelta(days=day), D0 + timedelta(days=filed), kind, 1001)


def test_score_cannot_see_the_future():
    past = [buy("a", 0, 10)]
    future = [buy("b", 5, 40), buy("c", 6, 41), buy("d", 7, 42, "Sale")]
    asof = D0 + timedelta(days=30)
    late_trades = {"a": [(D0 + timedelta(days=31), 50.0)] * 40}
    a = conviction.evaluate(context(txs={"X": past}), "X", asof)
    b = conviction.evaluate(context(txs={"X": past + future}, closed=late_trades, revenue={"X": [(D0 - timedelta(days=360), 1.0), (D0, 9.0)]}), "X", asof)
    assert a == b


def test_cluster_counts_people_not_trades():
    one = conviction.evaluate(context(txs={"X": [buy("a", i, 10) for i in range(9)]}), "X", D0 + timedelta(days=30))
    many = conviction.evaluate(context(txs={"X": [buy(f, 1, 10) for f in "abcd"]}), "X", D0 + timedelta(days=30))
    assert (one["parts"]["cluster"], many["parts"]["cluster"]) == (0.25, 1.0)


def test_short_records_are_shrunk():
    ctx = context(closed={"lucky": [(D0, 30.0)], "steady": [(D0, 10.0)] * 60})
    assert ctx.track_record("lucky", D0)[0] < 2 < ctx.track_record("steady", D0)[0]


def _events(edge, n=1500, seed=5):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        s = float(rng.uniform(0, 100))
        out.append({"ticker": "X", "filed": date(2023, 1, 1) + timedelta(days=int(rng.integers(0, 1200))), "score": s,
                    "fwd": {h: float(rng.normal(edge * (s - 50) / 50, 0.1)) for h in conviction.HORIZONS}, "base": dict.fromkeys(conviction.HORIZONS, 0.5)})
    return out


def test_noise_gives_neutral_and_real_edge_is_found():
    calls = [b["call"] for seed in range(6) for h in conviction.calibrate(_events(0, seed=seed))["horizons"].values() for b in h["bands"]]
    assert calls.count("Neutral") / len(calls) > 0.85
    strong = conviction.calibrate(_events(0.1))["horizons"]["90"]
    assert (strong["bands"][0]["call"], strong["bands"][2]["call"]) == ("Bearish", "Bullish")
    assert strong["rank_ic"]["low"] > 0


def test_calls_are_judged_against_the_typical_stock_not_a_coin_flip():
    # Every event has a 50% hit rate, but the typical stock only manages 40% over the same dates.
    weak_market = [{**e, "base": dict.fromkeys(conviction.HORIZONS, 0.4)} for e in _events(0)]
    assert {b["call"] for b in conviction.calibrate(weak_market)["horizons"]["30"]["bands"]} == {"Bullish"}
    up, flat_, down = series([100] * 5 + [120] * 5), series([100] * 10), series([100] * 5 + [90] * 5)
    base = conviction.BaseRate({"a": up, "b": flat_, "c": down}, series([100] * 5 + [105] * 5))
    assert base(flat_.days[0], flat_.days[9]) == pytest.approx(1 / 3)


class Row:
    def __init__(self, **kw):
        self.__dict__.update({"filer_id": "a", "ticker": "X", "asset_name": "X", "transaction_type": "Purchase", "transaction_date": D0,
                              "amount_range_min": 1001, "owner": "Self", "account": None, "filing_status": "New", **kw})


def test_amended_filing_counts_once_with_first_public_date():
    d1, d2 = D0 + timedelta(days=5), D0 + timedelta(days=50)
    rows = [Row(doc_id="1", filing_date=d1), Row(doc_id="2", filing_date=d2, filing_status="Amended")]
    assert [(r.doc_id, public) for r, public in current_rows(rows)] == [("2", d1)]
    assert current_rows([rows[0], Row(doc_id="3", filing_date=d2, filing_status="Deleted")]) == []
    assert len(current_rows([Row(doc_id="1", filing_date=d1), Row(doc_id="1", filing_date=d1)])) == 2


def test_growth_uses_years_known_by_the_exit():
    class Y:
        def __init__(self, y, rev):
            self.period_end, self.revenue, self.net_income, self.free_cash_flow = date(y, 12, 31), rev, rev / 10, rev / 5
    g = growth_during([Y(2022, 100), Y(2023, 150), Y(2024, 900)], date(2024, 1, 5), date(2024, 6, 1))
    assert (g["revenue_yoy"], g["fcf_margin"]) == (50.0, 20.0)
