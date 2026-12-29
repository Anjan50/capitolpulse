"""Market Bullishness Score, 0 to 100: an equal-weight average of eight readings.

Each reading is mapped to 0-100 on a fixed line between a bearish and a bullish
anchor. The anchors are judgement, written here in the open, not fitted to data.
"""
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from .series import Series


@dataclass
class Reading:
    key: str
    label: str
    unit: str
    bearish: float
    bullish: float
    why: str
    lag_days: int = 1  # how long after its date stamp the number is public


READINGS = [
    Reading("curve", "Yield curve, 10-year minus 2-year", "pts", -1.0, 1.5, "An upward slope usually goes with expansion"),
    Reading("real_yield", "10-year real yield, 3-month change", "pts", 0.6, -0.6, "Falling real yields ease pressure on valuations"),
    Reading("credit", "High-yield credit spread", "pts", 7.0, 2.5, "Tight spreads mean lenders see little default risk"),
    Reading("lending", "Banks tightening business loans (SLOOS)", "%", 40.0, -15.0, "Easier standards support credit growth"),
    Reading("factories", "Philadelphia and New York Fed factory surveys", "index", -20.0, 20.0, "Above zero means activity is growing", 20),
    Reading("copper_gold", "Copper-to-gold ratio, 3-month change", "%", -15.0, 15.0, "Rises when industrial demand beats fear"),
    Reading("vix", "VIX", "index", 32.0, 12.0, "Low expected volatility"),
    Reading("breadth", "Tracked stocks above their 200-day average", "%", 25.0, 75.0, "Broad participation is healthier than a few leaders"),
]
READINGS[3].lag_days = 40

UNAVAILABLE = [
    {"label": "S&P 500 forward EPS revisions", "reason": "No free source. Licensed by FactSet, LSEG and S&P."},
    {"label": "ISM Manufacturing and Services PMI", "reason": "ISM withdrew its data from FRED. The two regional Fed surveys stand in for it."},
    {"label": "SEC Form 4 insider buying", "reason": "Not connected yet. SEC bulk files require you to identify yourself with contact details."},
]
FRED = ["T10Y2Y", "DFII10", "DGS10", "BAMLH0A0HYM2", "DRTSCILM", "GACDFSA066MSFRBPHI", "GACDISA066MSFRBNY", "VIXCLS"]


class Points:
    def __init__(self, rows: list[tuple[date, float]]):
        rows = sorted(rows)
        self.days, self.values = [r[0] for r in rows], [r[1] for r in rows]

    def at(self, d: date, max_age: int = 130) -> float | None:
        i = bisect_right(self.days, d) - 1
        return self.values[i] if i >= 0 and (d - self.days[i]).days <= max_age else None


def breadth(universe: dict[str, Series], days: list[date]) -> Points:
    """Share of tracked stocks closing above their own 200-day average."""
    above, total = np.zeros(len(days)), np.zeros(len(days))
    ords = np.array([d.toordinal() for d in days])
    for s in universe.values():
        if len(s.days) < 201:
            continue
        adj = np.asarray(s.adj)
        c = np.cumsum(np.insert(adj, 0, 0.0))
        avg = (c[200:] - c[:-200]) / 200
        own = np.array([d.toordinal() for d in s.days])[199:]
        i = np.searchsorted(own, ords, side="right") - 1
        ok = (i >= 0) & (ords - own[np.clip(i, 0, None)] <= 7)
        above[ok] += (adj[199:] > avg)[i[ok]]
        total[ok] += 1
    return Points([(d, 100 * a / t) for d, a, t in zip(days, above, total) if t >= 20])


def raw_readings(d: date, fred: dict[str, Points], copper: Series | None, gold: Series | None, wide: Points) -> dict[str, float | None]:
    lag = {r.key: timedelta(days=r.lag_days) for r in READINGS}

    def get(series, key, back=0):
        return fred[series].at(d - lag[key] - timedelta(days=back)) if series in fred else None

    def ratio(day):
        if not copper or not gold:
            return None
        i, j = copper.on_or_before(day), gold.on_or_before(day)
        return None if i is None or j is None else copper.adj[i] / gold.adj[j]

    def diff(a, b):
        return None if a is None or b is None else a - b

    now, then = ratio(d), ratio(d - timedelta(days=91))
    surveys = [v for s in ("GACDFSA066MSFRBPHI", "GACDISA066MSFRBNY") if (v := get(s, "factories")) is not None]
    return {
        "curve": get("T10Y2Y", "curve"),
        "real_yield": diff(get("DFII10", "real_yield"), get("DFII10", "real_yield", 91)),
        "credit": get("BAMLH0A0HYM2", "credit"),
        "lending": get("DRTSCILM", "lending"),
        "factories": sum(surveys) / len(surveys) if surveys else None,
        "copper_gold": None if now is None or then is None else 100 * (now / then - 1),
        "vix": get("VIXCLS", "vix"),
        "breadth": wide.at(d, 10),
    }


def score_reading(r: Reading, value: float) -> float:
    return float(np.clip(100 * (value - r.bearish) / (r.bullish - r.bearish), 0, 100))


def score(raw: dict[str, float | None]) -> float | None:
    """Average of the readings that exist; needs at least half of them."""
    got = [score_reading(r, raw[r.key]) for r in READINGS if raw[r.key] is not None]
    return sum(got) / len(got) if len(got) >= len(READINGS) / 2 else None
