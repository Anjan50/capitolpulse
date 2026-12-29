"""Conviction Score and forecasts.

The score (0-100) is a fixed weighted sum of five signals. The weights are
judgement and are never tuned on results. Forecasts do not come from the score
directly: past filings are scored using only what was public on their filing
date and split into three bands. Today's forecast is how often that band went on
to beat the S&P 500.

The yardstick is not 50%. A few big winners carry the index, so the typical stock
trails it: over these dates the average tracked stock beats SPY well under half the
time. Each past filing is therefore compared with all tracked stocks over the same
dates, and a call is Bullish or Bearish only if the 95% interval clears that rate.
"""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np

from .series import Series, excess

WEIGHTS = {"cluster": 0.30, "track_record": 0.25, "committee": 0.15, "growth": 0.15, "macro": 0.15}
HORIZONS = (30, 90, 180)
WINDOW = timedelta(days=30)
PRIOR_TRADES = 20  # a filer needs about this many closed trades before their record outweighs the prior
BANDS = ("Low", "Middle", "High")


@dataclass
class Buy:
    filer_id: str
    day: date
    filed: date
    kind: str
    amount_min: int


@dataclass
class Context:
    """Everything the score may look at. Lookups take a date and must not see past it."""
    txs: dict[str, list[Buy]]  # by ticker
    closed: dict[str, list[tuple[date, float]]]  # filer -> (sale filed, actionable alpha %), sorted
    overlap: dict[tuple[str, str], bool]  # (filer, ticker)
    revenue: dict[str, list[tuple[date, float]]]  # ticker -> annual (period end, revenue), sorted
    macro: object  # .at(date) -> 0-100
    _record: dict = field(default_factory=dict)

    def track_record(self, filer: str, asof: date) -> tuple[float, int]:
        """Mean alpha of closed trades public by `asof`, shrunk toward zero."""
        key = (filer, asof)
        if key not in self._record:
            got = [max(-50.0, min(50.0, a)) for filed, a in self.closed.get(filer, []) if filed <= asof]
            self._record[key] = (sum(got) / (len(got) + PRIOR_TRADES), len(got))
        return self._record[key]

    def growth(self, ticker: str, asof: date) -> float | None:
        known = [v for end, v in self.revenue.get(ticker, []) if end + timedelta(days=90) <= asof]
        return known[-1] / known[-2] - 1 if len(known) >= 2 and known[-2] > 0 else None


def is_fresh(t: Buy, asof: date) -> bool:
    """Trades disclosed more than 180 days late carry no news and are never scored."""
    return asof - timedelta(days=180) <= t.day


def clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def evaluate(ctx: Context, ticker: str, asof: date) -> dict | None:
    seen = [t for t in ctx.txs.get(ticker, []) if t.filed <= asof]
    buys = [t for t in seen if t.kind == "Purchase"]
    if not buys:
        return None
    last = max(t.day for t in buys)
    recent = [t for t in buys if last - WINDOW <= t.day <= last]
    buyers = sorted({t.filer_id for t in recent})
    sellers = sorted({t.filer_id for t in seen if t.kind in ("Sale", "Sale Partial") and t.day >= last - WINDOW} - set(buyers))
    records = [ctx.track_record(f, asof) for f in buyers]
    alpha = sum(r[0] for r in records) / len(records)
    overlap = [f for f in buyers if ctx.overlap.get((f, ticker))]
    growth = ctx.growth(ticker, asof)
    macro = ctx.macro.at(asof)
    parts = {
        "cluster": min(1.0, len(buyers) / 4) * len(buyers) / (len(buyers) + len(sellers)),
        "track_record": clip01(0.5 + alpha / 10),  # +5% shrunk alpha scores full marks
        "committee": len(overlap) / len(buyers),
        "growth": 0.5 if growth is None else clip01(0.5 + growth / 0.4),  # +20% revenue scores full marks
        "macro": 0.5 if macro is None else macro / 100,
    }
    return {
        "score": round(100 * sum(WEIGHTS[k] * v for k, v in parts.items()), 1),
        "parts": {k: round(v, 3) for k, v in parts.items()},
        "buyers": buyers, "sellers": sellers, "overlap": overlap, "growth": growth, "shrunk_alpha": round(alpha, 2),
        "last_buy": last, "first_filed": min(t.filed for t in recent), "last_filed": max(t.filed for t in recent),
        "max_lag": max((t.filed - t.day).days for t in recent), "largest_min": max(t.amount_min for t in recent),
    }


class BaseRate:
    """Share of all tracked stocks that beat SPY between two dates."""

    def __init__(self, prices: dict[str, Series], spy: Series):
        self.spy, self.known = spy, {}
        col = {d: i for i, d in enumerate(spy.days)}
        self.grid = np.full((len(prices), len(spy.days)), np.nan)
        for row, s in enumerate(prices.values()):
            at = [(col[d], a) for d, a in zip(s.days, s.adj) if d in col]
            if at:
                i, a = zip(*at)
                self.grid[row, list(i)] = a

    def __call__(self, start: date, end: date) -> float | None:
        if (start, end) not in self.known:
            i, j = self.spy.on_or_before(start), self.spy.on_or_before(end)
            gain = self.grid[:, j] / self.grid[:, i] - 1
            gain = gain[np.isfinite(gain)]
            self.known[start, end] = float((gain > self.spy.ret(i, j)).mean()) if len(gain) else None
        return self.known[start, end]


def history(ctx: Context, prices: dict[str, Series], spy: Series) -> list[dict]:
    """Score every past (ticker, filing date) and record what happened next, as far as it is known."""
    out, base = [], BaseRate(prices, spy)
    for ticker, txs in ctx.txs.items():
        s = prices.get(ticker)
        if not s:
            continue
        for filed in sorted({t.filed for t in txs if t.kind == "Purchase" and is_fresh(t, t.filed)}):
            entry = s.after(filed)
            e = evaluate(ctx, ticker, filed)
            exits = {h: None if entry is None else s.on_or_after(s.days[entry] + timedelta(days=h)) for h in HORIZONS}
            fwd = {h: excess(s, spy, entry, j) for h, j in exits.items()}
            out.append({**e, "ticker": ticker, "filed": filed, "fwd": fwd,
                        "base": {h: None if fwd[h] is None else base(s.days[entry], s.days[j]) for h, j in exits.items()}})
    return out


def _ranks(x: np.ndarray) -> np.ndarray:
    _, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - (n - 1) / 2)[inv]


def interval(num: np.ndarray, den: np.ndarray, z: float = 1.95996) -> tuple[float, float]:
    """Interval (95% unless z says otherwise) for sum(num)/sum(den), treating each time block as one observation.
    Uses Student's t, because 180-day windows leave only a handful of blocks."""
    n, mean = len(num), num.sum() / den.sum()
    se = np.sqrt(n / (n - 1) * ((num - mean * den) ** 2).sum()) / den.sum()
    v = n - 1
    t = z + (z**3 + z) / (4 * v) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * v**2)
    return float(mean - t * se), float(mean + t * se)


def calibrate(events: list[dict]) -> dict:
    """How each score band did. Blocks as long as the horizon, since overlapping windows move together."""
    events = [e for e in events if any(v is not None for v in e["fwd"].values())]
    if len(events) < 60:
        return {"events": len(events), "cuts": None, "horizons": {}}
    scores = np.array([e["score"] for e in events])
    cuts = [float(c) for c in np.percentile(scores, [100 / 3, 200 / 3])]
    result = {"events": len(events), "cuts": cuts, "horizons": {}}
    for h in HORIZONS:
        rows = [(e["score"], e["fwd"][h], (e["filed"].year * 12 + e["filed"].month - 1) // (h // 30), e["base"][h]) for e in events if e["fwd"][h] is not None]
        bands = []
        for b, name in enumerate(BANDS):
            sub = [r for r in rows if band(r[0], cuts) == b]
            groups = defaultdict(list)
            for _, x, block, usual in sub:
                groups[block].append((x > 0) - usual)
            if len(sub) < 20 or len(groups) < 5:
                bands.append({"band": name, "n": len(sub), "p_beat": None})
                continue
            edge = np.array([sum(g) for g in groups.values()], float)
            size = np.array([len(g) for g in groups.values()], float)
            usual = float(np.mean([r[3] for r in sub]))
            x = np.array([r[1] for r in sub]) * 100
            lo, hi = interval(edge, size)
            p10, p50, p90 = np.percentile(x, [10, 50, 90])
            bands.append({"band": name, "n": len(sub), "blocks": len(groups), "p_beat": round(float((x > 0).mean()), 4), "p_usual": round(usual, 4),
                          "p_low": round(max(0.0, usual + lo), 4), "p_high": round(min(1.0, usual + hi), 4), "call": call(lo, hi),
                          "excess_p10": round(float(p10), 2), "excess_median": round(float(p50), 2), "excess_p90": round(float(p90), 2)})
        # Does a higher score go with a better outcome? Rank correlation inside each block.
        by_block = defaultdict(list)
        for s, x, block, _ in rows:
            by_block[block].append((s, x))
        ics = [float(np.corrcoef(_ranks(a[:, 0]), _ranks(a[:, 1]))[0, 1]) for g in by_block.values()
               if len(g) >= 20 and np.ptp((a := np.array(g))[:, 0]) > 0 and np.ptp(a[:, 1]) > 0]
        ic = None
        if len(ics) >= 5:
            lo, hi = interval(np.array(ics), np.ones(len(ics)))
            ic = {"mean": round(float(np.mean(ics)), 4), "low": round(lo, 4), "high": round(hi, 4), "blocks": len(ics)}
        result["horizons"][str(h)] = {"bands": bands, "rank_ic": ic, "n": len(rows)}
    return result


def band(score: float, cuts: list[float]) -> int:
    return int(score > cuts[0]) + int(score > cuts[1])


def call(edge_low: float, edge_high: float) -> str:
    return "Bullish" if edge_low > 0 else "Bearish" if edge_high < 0 else "Neutral"


def forecast(ev: dict, model: dict, stock: Series | None, today: date) -> tuple[list[dict], list[str]]:
    flags = []
    if ev["max_lag"] > 45:
        flags.append(f"Filed late: up to {ev['max_lag']} days after the trade, past the 45-day limit")
    elif ev["max_lag"] > 30:
        flags.append(f"Slow filing: up to {ev['max_lag']} days after the trade")
    if stock:
        i, j = stock.on_or_after(ev["last_buy"]), stock.after(ev["last_filed"])
        moved = stock.ret(i, j if j is not None else len(stock.days) - 1)
        if moved is not None and abs(moved) >= 0.05:
            flags.append(f"Price moved {moved * 100:+.1f}% between the trade and the first close after filing")
    if (today - ev["last_filed"]).days > 60:
        flags.append(f"Old news: the latest purchase was filed {(today - ev['last_filed']).days} days ago")
    if len(ev["buyers"]) == 1:
        flags.append("Only one buyer")
    if ev["sellers"]:
        flags.append(f"{len(ev['sellers'])} other lawmaker{'s' if len(ev['sellers']) > 1 else ''} sold in the same period")
    if ev["largest_min"] <= 1001:
        flags.append("Every purchase was in the smallest range, $1,001 to $15,000")
    if ev["growth"] is None:
        flags.append("No revenue history, so growth was scored neutral")
    out = []
    if model.get("cuts"):
        b = band(ev["score"], model["cuts"])
        for h in HORIZONS:
            row = model["horizons"][str(h)]["bands"][b]
            out.append({"days": h, "call": "Neutral", **row} if row["p_beat"] is None else {"days": h, **row})
    return out, flags
