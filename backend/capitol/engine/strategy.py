"""Would copying Congress have made money? Simple rules, replayed week by week.

Every rule sees only filings that were public before the day it trades. Once a week it
holds each qualifying stock for 90 days after its filing, at most 5% per stock, with
whatever is left in the S&P 500 fund, and pays a cost on everything it trades.

Five rules are tested at once, so one can look good by luck. Each verdict therefore
needs a 99% interval, which keeps the chance of any false verdict near 5%.
"""
from collections import defaultdict
from datetime import date, timedelta

import numpy as np

from .conviction import Buy, interval, is_fresh
from .series import Series, excess

HOLD = timedelta(days=90)
CAP = 0.05
COST = 0.001  # of the value traded, each way
STEP = 5  # trading days between updates
BLOCK = 4  # updates per block when judging a rule: about a month
START = 10_000

RULES = [
    ("all", "Copy every purchase", "Buy whatever any lawmaker reports buying.", lambda e: True),
    ("cluster", "Copy when two or more agree", "Buy only when at least two lawmakers bought the same stock within 30 days.", lambda e: len(e["buyers"]) >= 2),
    ("committee", "Copy lawmakers who oversee the industry", "Buy only when a buyer sits on a committee that oversees that industry.", lambda e: bool(e["overlap"])),
    ("large", "Copy only big purchases", "Buy only when a purchase was reported above $50,000.", lambda e: e["largest_min"] > 50_000),
    ("record", "Copy past winners", "Buy only when the buyers' earlier trades had beaten the market.", lambda e: e["shrunk_alpha"] > 0),
]


class Grid:
    """Adjusted closes of every stock on the S&P 500 fund's trading days."""

    def __init__(self, prices: dict[str, Series], spy: Series):
        self.days, self.spy = spy.days, np.array(spy.adj)
        self.row = {t: i for i, t in enumerate(prices)}
        col = {d: i for i, d in enumerate(spy.days)}
        raw = np.full((len(prices), len(spy.days)), np.nan)
        for i, s in enumerate(prices.values()):
            at = [(col[d], a) for d, a in zip(s.days, s.adj) if d in col]
            if at:
                c, a = zip(*at)
                raw[i, list(c)] = a
        seen = np.where(np.isfinite(raw), np.arange(raw.shape[1]), -1)
        self.last = np.maximum.accumulate(seen, axis=1)  # column of the latest real price
        self.px = np.where(self.last >= 0, np.take_along_axis(raw, np.maximum(self.last, 0), axis=1), np.nan)

    def tradable(self, r: int, c: int) -> bool:
        return self.last[r, c] >= 0 and c - self.last[r, c] < STEP


def held(signals: list[tuple[str, date]], grid: Grid, c: int) -> list[int]:
    """Stocks whose filing was public before this day and is under 90 days old."""
    day = grid.days[c]
    return sorted({r for t, d in signals if d < day <= d + HOLD and (r := grid.row.get(t)) is not None and grid.tradable(r, c)})


def simulate(signals: list[tuple[str, date]], grid: Grid, start: int) -> dict:
    """Portfolio value on every trading day from `start`, after costs."""
    n_days, n = len(grid.days), len(grid.row)
    value, curve, traded, sizes = 1.0, np.ones(n_days - start), 0.0, []
    now = np.zeros(n + 1)  # current weights; the last slot is the S&P 500 fund
    now[n] = 1.0
    for c in range(start, n_days - 1, STEP):
        rows = held(signals, grid, c)
        want = np.zeros(n + 1)
        if rows:
            want[rows] = min(CAP, 1 / len(rows))
        want[n] = 1 - want[:n].sum()
        turnover = np.abs(want - now).sum()
        traded += turnover / 2
        sizes.append(len(rows))
        value *= 1 - COST * turnover
        end = min(c + STEP, n_days - 1)
        growth = grid.spy[c:end + 1] / grid.spy[c] * want[n]
        if rows:
            growth = growth + want[rows] @ (grid.px[rows, c:end + 1] / grid.px[rows, c][:, None])
        curve[c - start:end + 1 - start] = value * growth
        now = np.zeros(n + 1)
        now[n] = want[n] * grid.spy[end] / grid.spy[c] / growth[-1]
        if rows:
            now[rows] = want[rows] * grid.px[rows, end] / grid.px[rows, c] / growth[-1]
        value = curve[end - start]
    return {"curve": curve, "turnover": traded, "sizes": sizes}


def verdict(curve: np.ndarray, market: np.ndarray) -> dict:
    """Is the monthly gap to the market clearly above or below zero?"""
    at = np.arange(0, len(curve), STEP * BLOCK)
    gap = curve[at][1:] / curve[at][:-1] - market[at][1:] / market[at][:-1]
    if len(gap) < 12:
        return {"call": "Neutral", "gap_low": None, "gap_high": None}
    lo, hi = interval(gap, np.ones(len(gap)), z=2.57583)
    year = 252 / (STEP * BLOCK) * 100
    return {"call": "Bullish" if lo > 0 else "Bearish" if hi < 0 else "Neutral", "gap_low": round(lo * year, 1), "gap_high": round(hi * year, 1)}


def _stats(curve: np.ndarray) -> dict:
    years = (len(curve) - 1) / 252
    return {"final": round(START * float(curve[-1])), "annual": round(100 * (float(curve[-1]) ** (1 / years) - 1), 1),
            "worst_fall": round(100 * float((curve / np.maximum.accumulate(curve) - 1).min()), 1)}


def delay(txs: dict[str, list[Buy]], prices: dict[str, Series], spy: Series) -> dict | None:
    """How a purchase did against the market before, and for 90 days after, the public could see it."""
    before, after = defaultdict(list), defaultdict(list)
    for ticker, ts in txs.items():
        s = prices.get(ticker)
        if not s:
            continue
        for t in {(t.day, t.filed) for t in ts if t.kind == "Purchase" and is_fresh(t, t.filed)}:
            i, j = s.on_or_after(t[0]), s.after(t[1])
            if i is None or j is None:
                continue
            k = s.on_or_after(s.days[j] + HOLD)
            a, b = excess(s, spy, i, j), excess(s, spy, j, k)
            if a is not None and b is not None:
                block = (t[1].year * 12 + t[1].month - 1) // 3
                before[block].append(a), after[block].append(b)
    if len(before) < 5:
        return None
    out = {"n": sum(map(len, before.values()))}
    for name, groups in (("before", before), ("after", after)):
        lo, hi = interval(np.array([sum(g) for g in groups.values()]), np.array([len(g) for g in groups.values()], float))
        out[name] = {"mean": round(100 * sum(map(sum, groups.values())) / out["n"], 2), "low": round(100 * lo, 2), "high": round(100 * hi, 2)}
    return out


def sectors(txs: dict[str, list[Buy]], sector_of: dict[str, str | None], today: date) -> list[dict]:
    """Which industries lawmakers bought and sold in the last 90 days, counting people and not dollars,
    so one member's bulk trading cannot decide the answer."""
    buy, sell, names = defaultdict(set), defaultdict(set), defaultdict(lambda: defaultdict(set))
    for ticker, ts in txs.items():
        sector = sector_of.get(ticker)
        for t in ts if sector else []:
            if t.filed <= today and t.day >= today - HOLD:
                (buy if t.kind == "Purchase" else sell)[sector].add(t.filer_id)
                if t.kind == "Purchase":
                    names[sector][ticker].add(t.filer_id)
    out = []
    for s in buy.keys() | sell.keys():
        b, x = len(buy[s]), len(sell[s])
        call = "Neutral" if b + x < 10 or max(b, x) < 1.25 * min(b, x) else "Bullish" if b > x else "Bearish"
        top = sorted(names[s], key=lambda t: (-len(names[s][t]), t))[:4]
        out.append({"sector": s, "buyers": b, "sellers": x, "call": call, "top": top})
    return sorted(out, key=lambda r: (r["sellers"] - r["buyers"], -r["buyers"], r["sector"]))


def run(events: list[dict], txs: dict[str, list[Buy]], prices: dict[str, Series], spy: Series, sector_of: dict, today: date) -> dict:
    base = {"rules": [], "delay": delay(txs, prices, spy), "sectors": sectors(txs, sector_of, today), "market": None,
            "cost_pct": COST * 100, "cap_pct": CAP * 100, "hold_days": HOLD.days, "start_value": START}
    if not events:
        return base
    grid = Grid(prices, spy)
    first = min(e["filed"] for e in events) + timedelta(days=30)
    start = next((i for i, d in enumerate(grid.days) if d >= first), None)
    if start is None or len(grid.days) - start < 126:
        return base
    market = grid.spy[start:] / grid.spy[start]
    points = sorted({*range(0, len(market), STEP), len(market) - 1})
    line = lambda curve: [round(START * float(curve[i])) for i in points]
    base |= {"from": grid.days[start], "to": grid.days[-1], "days": [grid.days[start + i] for i in points], "market": {**_stats(market), "curve": line(market)}}

    def result(signals):
        r = simulate(signals, grid, start)
        years = (len(market) - 1) / 252
        return {**_stats(r["curve"]), **verdict(r["curve"], market), "curve": line(r["curve"]), "avg_stocks": round(float(np.mean(r["sizes"]))),
                "turnover": round(100 * r["turnover"] / years)}

    ticker = {i: t for t, i in grid.row.items()}
    for key, name, how, keep in RULES:
        signals = [(e["ticker"], e["filed"]) for e in events if keep(e)]
        newest = defaultdict(lambda: date.min)
        for t, d in signals:
            newest[t] = max(newest[t], d)
        rows = [ticker[r] for r in held(signals, grid, len(grid.days) - 1)]
        rows.sort(key=lambda t: (newest[t], t), reverse=True)
        base["rules"].append({"key": key, "name": name, "how": how, "signals": len(signals), **result(signals),
                              "holds": len(rows), "weight": round(100 * min(CAP, 1 / len(rows)), 1) if rows else 0,
                              "today": [{"ticker": t, "filed": newest[t]} for t in rows[:20]]})
    # Nobody outside could do this: it buys on the day of the trade, before the filing exists.
    early = [(tk, t.day) for tk, ts in txs.items() for t in ts if t.kind == "Purchase" and is_fresh(t, t.filed)]
    base["foresight"] = result(early)
    return base
