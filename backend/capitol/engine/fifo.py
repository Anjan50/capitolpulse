"""Pairs each lawmaker's purchases with later sales, first in, first out.

Disclosures give dollar ranges, not share counts, so shares are estimated as the
midpoint of the range divided by that day's close. Two rules follow from the form:

* "S" means the whole position was sold, so it closes every matching open lot.
* "S (partial)" closes only the estimated number of shares.

Lots are matched within one lawmaker, ticker and owner. If the sale names an
account that has open lots, only that account's lots are used.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from .series import Series, excess

EQUITY = {"ST", "EF"}  # options, bonds and funds are not comparable share for share


@dataclass
class Tx:
    id: int
    filer_id: str
    ticker: str
    owner: str
    account: str | None
    kind: str
    day: date
    filed: date
    amount_min: int
    amount_max: int | None

    @property
    def midpoint(self) -> float:
        return (self.amount_min + (self.amount_max or self.amount_min)) / 2


@dataclass
class Lot:
    buy: Tx
    shares: float
    cost: float


@dataclass
class Match:
    buy: Tx
    sell: Tx | None
    shares: float
    cost: float


def match_fifo(txs: list[Tx], price_on) -> tuple[list[Match], list[Tx]]:
    """Returns matches (sell=None for open lots) and sales with no known purchase.

    `price_on(ticker, day)` gives a close or None; without a price a row is skipped.
    """
    groups: dict[tuple, list[Tx]] = defaultdict(list)
    for t in txs:
        if t.kind != "Exchange":
            groups[t.filer_id, t.ticker, t.owner].append(t)
    matches, unmatched = [], []
    for group in groups.values():
        group.sort(key=lambda t: (t.day, t.kind != "Purchase", t.id))
        lots: list[Lot] = []
        for t in group:
            price = price_on(t.ticker, t.day)
            if not price:
                continue
            shares = t.midpoint / price
            if t.kind == "Purchase":
                lots.append(Lot(t, shares, t.midpoint))
                continue
            same = [x for x in lots if t.account and x.buy.account == t.account]
            pool = same or lots
            if not pool:
                unmatched.append(t)
                continue
            left = float("inf") if t.kind == "Sale" else shares
            for lot in list(pool):
                if left <= 1e-9:
                    break
                take = min(left, lot.shares)
                cost = lot.cost * take / lot.shares
                matches.append(Match(lot.buy, t, take, cost))
                lot.shares -= take
                lot.cost -= cost
                left -= take
                if lot.shares <= 1e-9:
                    lots.remove(lot)
        matches += [Match(x.buy, None, x.shares, x.cost) for x in lots]
    return matches, unmatched


def measure(m: Match, stock: Series, spy: Series, today: date) -> dict:
    """Return and alpha from the trade date, and from the first close after the filing."""
    end = stock.on_or_after(m.sell.day) if m.sell else len(stock.days) - 1
    if not m.sell and (today - stock.days[-1]).days > 14:
        end = None  # delisted or stale, so an open position can't be marked
    own, public = stock.on_or_after(m.buy.day), stock.after(m.buy.filed)
    r, a = stock.ret(own, end), excess(stock, spy, own, end)
    pr, pa = stock.ret(public, end), excess(stock, spy, public, end)
    pct = lambda x: None if x is None else round(x * 100, 3)
    return {
        "filer_id": m.buy.filer_id, "ticker": m.buy.ticker, "owner": m.buy.owner,
        "buy_transaction_id": m.buy.id, "sell_transaction_id": m.sell.id if m.sell else None,
        "buy_date": m.buy.day, "buy_filed": m.buy.filed,
        "sell_date": m.sell.day if m.sell else None, "sell_filed": m.sell.filed if m.sell else None,
        "est_shares": round(m.shares, 4), "est_cost": round(m.cost, 2),
        "holding_days": ((m.sell.day if m.sell else today) - m.buy.day).days,
        "return_pct": pct(r), "spy_return_pct": pct(None if r is None or a is None else r - a), "alpha_pct": pct(a),
        "actionable_return_pct": pct(pr), "actionable_alpha_pct": pct(pa),
    }
