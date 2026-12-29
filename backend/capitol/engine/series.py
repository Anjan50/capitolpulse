"""A daily price series with the few lookups the engines need."""
from bisect import bisect_left, bisect_right
from datetime import date, timedelta

MAX_GAP = timedelta(days=7)  # further than this from a wanted date means no usable price


class Series:
    def __init__(self, days: list[date], close: list[float], adj: list[float]):
        self.days, self.close, self.adj = days, close, adj

    def on_or_after(self, d: date) -> int | None:
        i = bisect_left(self.days, d)
        return i if i < len(self.days) and self.days[i] - d <= MAX_GAP else None

    def after(self, d: date) -> int | None:
        return self.on_or_after(d + timedelta(days=1))

    def on_or_before(self, d: date) -> int | None:
        i = bisect_right(self.days, d) - 1
        return i if i >= 0 and d - self.days[i] <= MAX_GAP else None

    def ret(self, i: int | None, j: int | None) -> float | None:
        """Total return between two positions, dividends included."""
        return None if i is None or j is None or j < i else self.adj[j] / self.adj[i] - 1


def excess(stock: Series, spy: Series, i: int | None, j: int | None) -> float | None:
    """Stock return minus SPY return over exactly the same dates."""
    r = stock.ret(i, j)
    if r is None:
        return None
    s = spy.ret(spy.on_or_before(stock.days[i]), spy.on_or_before(stock.days[j]))
    return None if s is None else r - s
