"""Turns stored disclosures and market data into trades, scores and page data."""
import json
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median

from sqlalchemy import select
from sqlalchemy.engine import Connection, Engine

from . import db
from .engine import conviction, macro, strategy
from .engine.fifo import EQUITY, Tx, match_fifo, measure
from .engine.sectors import overlapping
from .engine.series import Series
from .sources import current_ticker, dumps

LATE_AFTER = 45


def load_series(conn: Connection) -> dict[str, Series]:
    p = db.prices.c
    out, cur, cols = {}, None, None
    for t, d, c, a in conn.execute(select(p.ticker, p.day, p.close, p.adj_close).order_by(p.ticker, p.day)):
        if t != cur:
            cur, cols = t, ([], [], [])
            out[t] = Series(*cols)
        cols[0].append(d), cols[1].append(c), cols[2].append(a)
    return out


def current_rows(rows: list) -> list[tuple[object, date]]:
    """Drop superseded rows. The same trade reported in two filings counts once,
    using the newest filing's row but the earliest date it was public."""
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r.filer_id, r.ticker or r.asset_name, r.transaction_type, r.transaction_date, r.amount_range_min, r.owner, r.account][r.filing_date, r.doc_id].append(r)
    out = []
    for by_doc in groups.values():
        newest = by_doc[max(by_doc)]
        first_public = min(by_doc)[0]
        out += [(r, first_public) for r in newest if (r.filing_status or "") != "Deleted"]
    return out


def growth_during(annual: list, start: date, end: date) -> dict | None:
    """Latest fiscal year that ended by `end`, against the year before."""
    known = [a for a in annual if a.period_end <= end]
    if len(known) < 2 or known[-1].period_end < start - timedelta(days=370):
        return None
    now, prev = known[-1], known[-2]
    yoy = lambda a, b: round(100 * (a / b - 1), 1) if a is not None and b and b > 0 else None
    return {"year_end": now.period_end, "revenue_yoy": yoy(now.revenue, prev.revenue), "net_income_yoy": yoy(now.net_income, prev.net_income),
            "fcf_margin": round(100 * now.free_cash_flow / now.revenue, 1) if now.free_cash_flow is not None and now.revenue else None}


def run(eng: Engine, today: date | None = None, demo: bool = False) -> dict:
    today = today or date.today()
    with eng.connect() as conn:
        prices = load_series(conn)
        filers = {f.id: f for f in conn.execute(select(db.filers))}
        companies = {c.ticker: c for c in conn.execute(select(db.companies))}
        filings = conn.execute(select(db.filings).order_by(db.filings.c.filing_date.desc(), db.filings.c.doc_id.desc())).all()
        joined = select(db.transactions, db.filings.c.filer_id, db.filings.c.filing_date).join(db.filings).order_by(db.transactions.c.id)
        raw = conn.execute(joined).all()
        funda = defaultdict(lambda: {"Q": [], "A": []})
        for f in conn.execute(select(db.fundamentals).order_by(db.fundamentals.c.period_end)):
            funda[f.ticker][f.period].append(f)
        fred = defaultdict(list)
        for m in conn.execute(select(db.macro_points)):
            fred[m.series].append((m.day, m.value))
    fred = {k: macro.Points(v) for k, v in fred.items()}
    spy = prices.get("SPY")
    if not spy:
        raise RuntimeError("No SPY prices stored; run the price sync first")

    rows = current_rows(raw)
    # A trade dated after its own filing is a typo on the form; it is shown but never scored.
    txs = [Tx(r.id, r.filer_id, current_ticker(r.ticker), r.owner, r.account, r.transaction_type, r.transaction_date, public, r.amount_range_min, r.amount_range_max)
           for r, public in rows if r.ticker and r.asset_type in EQUITY and r.transaction_date <= r.filing_date]

    # --- FIFO trades ---
    def price_on(ticker, day):
        s = prices.get(ticker)
        i = s.on_or_after(day) if s else None
        return None if i is None else s.close[i]

    matches, unmatched = match_fifo(txs, price_on)
    trades = [measure(m, prices[m.buy.ticker], spy, today) for m in matches]
    for i, t in enumerate(trades, 1):
        t["id"] = i

    # --- Macro score, weekly plus today ---
    stocks = {k: v for k, v in prices.items() if k not in ("SPY", "HG=F", "GC=F")}
    start = spy.days[0] + timedelta(days=330)
    weeks = [start + timedelta(days=7 * i) for i in range((today - start).days // 7 + 1)]
    if weeks[-1] != today:
        weeks.append(today)
    wide = macro.breadth(stocks, weeks)
    raw_by_week = {d: macro.raw_readings(d, fred, prices.get("HG=F"), prices.get("GC=F"), wide) for d in weeks}
    macro_points = macro.Points([(d, s) for d, r in raw_by_week.items() if (s := macro.score(r)) is not None])

    # --- Conviction ---
    by_ticker = defaultdict(list)
    for t in txs:
        by_ticker[t.ticker].append(conviction.Buy(t.filer_id, t.day, t.filed, t.kind, t.amount_min))
    closed = defaultdict(list)
    for t in trades:
        if t["sell_date"] and t["actionable_alpha_pct"] is not None:
            closed[t["filer_id"]].append((max(t["sell_filed"], t["buy_filed"]), t["actionable_alpha_pct"]))
    codes = {f.id: [c["code"] for c in json.loads(f.committees)] for f in filers.values()}
    overlap = {}
    for ticker, ts in by_ticker.items():
        c = companies.get(ticker)
        for f in {t.filer_id for t in ts}:
            overlap[f, ticker] = overlapping(codes[f], c.sector if c else None, c.industry if c else None)
    ctx = conviction.Context(
        txs=by_ticker, closed=closed, overlap=overlap, macro=macro_points,
        revenue={k: [(a.period_end, a.revenue) for a in v["A"] if a.revenue] for k, v in funda.items()})
    events = conviction.history(ctx, prices, spy)
    model = conviction.calibrate(events)
    forecasts = {}
    for ticker, ts in by_ticker.items():
        if not any(t.kind == "Purchase" and conviction.is_fresh(t, today) for t in ts):
            continue
        ev = conviction.evaluate(ctx, ticker, today)
        horizons, flags = conviction.forecast(ev, model, prices.get(ticker), today)
        forecasts[ticker] = {**ev, "horizons": horizons, "flags": flags,
                             "overlap_committees": sorted({c for f in ev["overlap"] for c in overlap[f, ticker]})}

    pages = _pages(today, demo, filers, companies, filings, raw, rows, trades, unmatched, funda, forecasts, model,
                   raw_by_week, macro_points, prices, fred, closed, ctx)
    pages["strategy"] = strategy.run(events, by_ticker, stocks, spy, {k: c.sector for k, c in companies.items()}, today)
    for rule in pages["strategy"]["rules"]:
        for h in rule["today"]:
            c = companies.get(h["ticker"])
            h["name"] = c.name if c and c.name else h["ticker"]
    with eng.begin() as conn:
        db.replace_all(conn, db.trades, trades)
        db.replace_all(conn, db.forecasts, [{"ticker": k, "as_of": today, "score": v["score"], "detail": dumps(v)} for k, v in forecasts.items()])
        db.replace_all(conn, db.views, [{"path": k, "body": dumps(v)} for k, v in pages.items()])
    return pages["meta"]


def _latest(purchases: list[dict], per_filing: int = 2, limit: int = 15) -> list[dict]:
    """Newest purchases, capped per filing so one bulk disclosure can't fill the list."""
    seen, out = Counter(), []
    for x in sorted(purchases, key=lambda x: (x["filed"], x["date"]), reverse=True):
        seen[x["doc"]] += 1
        if seen[x["doc"]] <= per_filing:
            out.append(x)
    return out[:limit]


def _call(f: dict | None, days: int = 90) -> str | None:
    return next((h["call"] for h in f["horizons"] if h["days"] == days), None) if f else None


def _pages(today, demo, filers, companies, filings, raw, rows, trades, unmatched, funda, forecasts, model,
           raw_by_week, macro_points, prices, fred, closed, ctx) -> dict[str, object]:
    pages: dict[str, object] = {}
    doc = {r.id: r.doc_id for r in raw}
    name = lambda f: filers[f].name
    company = lambda t: companies[t].name if t in companies and companies[t].name else t

    def tx_json(r, public):
        return {"doc": r.doc_id, "filer": r.filer_id, "name": name(r.filer_id), "party": filers[r.filer_id].party, "ticker": current_ticker(r.ticker),
                "asset": r.asset_name, "asset_type": r.asset_type, "type": r.transaction_type, "date": r.transaction_date, "filed": public,
                "lag": (public - r.transaction_date).days, "min": r.amount_range_min, "max": r.amount_range_max, "owner": r.owner}

    def trade_json(t):
        keep = ("filer_id", "ticker", "owner", "buy_date", "buy_filed", "sell_date", "sell_filed", "est_cost", "holding_days", "return_pct",
                "alpha_pct", "actionable_return_pct", "actionable_alpha_pct")
        return {**{k: t[k] for k in keep}, "name": name(t["filer_id"]), "company": company(t["ticker"]), "buy_doc": doc[t["buy_transaction_id"]],
                "sell_doc": doc.get(t["sell_transaction_id"]),
                "growth": growth_during(funda[t["ticker"]]["A"], t["buy_date"], t["sell_date"] or today) if t["ticker"] in funda else None}

    tx_by_filer, tx_by_ticker = defaultdict(list), defaultdict(list)
    for r, public in rows:
        j = tx_json(r, public)
        tx_by_filer[r.filer_id].append(j)
        if r.ticker and r.asset_type in EQUITY:
            tx_by_ticker[j["ticker"]].append(j)
    trades_by_filer, trades_by_ticker = defaultdict(list), defaultdict(list)
    for t in trades:
        trades_by_filer[t["filer_id"]].append(t)
        trades_by_ticker[t["ticker"]].append(t)
    no_buy = Counter(t.filer_id for t in unmatched)

    # --- Politicians ---
    politicians = []
    for fid, f in filers.items():
        mine = trades_by_filer[fid]
        done = [t for t in mine if t["sell_date"]]
        rets = [t["return_pct"] for t in done if t["return_pct"] is not None]
        alphas = [t["alpha_pct"] for t in done if t["alpha_pct"] is not None]
        act = [t["actionable_alpha_pct"] for t in done if t["actionable_alpha_pct"] is not None]
        tx = sorted(tx_by_filer[fid], key=lambda x: (x["filed"], x["date"]), reverse=True)
        if not tx and not any(x.filer_id == fid for x in filings):
            continue
        shrunk, n = ctx.track_record(fid, today)
        lags = [x["lag"] for x in tx if x["lag"] >= 0]
        row = {
            "id": fid, "name": f.name, "party": f.party, "chamber": f.chamber, "seat": f.state_district, "transactions": len(tx),
            "purchases": sum(x["type"] == "Purchase" for x in tx), "closed": len(done), "open": len(mine) - len(done),
            "win_rate": round(100 * sum(x > 0 for x in rets) / len(rets), 1) if rets else None,
            "beat_rate": round(100 * sum(x > 0 for x in alphas) / len(alphas), 1) if alphas else None,
            "median_holding": round(median(t["holding_days"] for t in done)) if done else None,
            "mean_alpha": round(sum(alphas) / len(alphas), 2) if alphas else None,
            "mean_actionable_alpha": round(sum(act) / len(act), 2) if act else None,
            "shrunk_alpha": round(shrunk, 2) if n else None, "scored_trades": n,
            "median_lag": round(median(lags)) if lags else None, "late": sum(x > LATE_AFTER for x in lags), "last_filed": tx[0]["filed"] if tx else None,
        }
        politicians.append(row)
        pages[f"politicians/{fid}"] = {
            **row, "committees": json.loads(f.committees), "sales_without_purchase": no_buy[fid],
            "closed_trades": [trade_json(t) for t in sorted(done, key=lambda t: t["sell_date"], reverse=True)],
            "open_trades": [trade_json(t) for t in sorted((t for t in mine if not t["sell_date"]), key=lambda t: t["buy_date"], reverse=True)],
            "recent": tx[:100],
        }
    politicians.sort(key=lambda p: p["transactions"], reverse=True)
    pages["politicians"] = politicians

    # --- Companies ---
    listing = []
    for ticker, tx in tx_by_ticker.items():
        c, f = companies.get(ticker), forecasts.get(ticker)
        buyers = {x["filer"] for x in tx if x["type"] == "Purchase"}
        row = {"ticker": ticker, "name": company(ticker), "sector": c.sector if c else None, "industry": c.industry if c else None,
               "buys": sum(x["type"] == "Purchase" for x in tx), "sells": sum(x["type"].startswith("Sale") for x in tx), "buyers": len(buyers),
               "last_filed": max(x["filed"] for x in tx), "score": f["score"] if f else None, "call": _call(f), "priced": ticker in prices}
        listing.append(row)
        fd = funda.get(ticker, {"Q": [], "A": []})
        fj = lambda items: [{"end": q.period_end, "revenue": q.revenue, "net_income": q.net_income, "fcf": q.free_cash_flow, "eps": q.diluted_eps} for q in items]
        pages[f"companies/{ticker}"] = {
            **row, "forecast": {**f, "buyers": [{"id": b, "name": name(b), "overlap": b in f["overlap"]} for b in f["buyers"]],
                                "sellers": [{"id": b, "name": name(b)} for b in f["sellers"]]} if f else None,
            "quarters": fj(fd["Q"]), "years": fj(fd["A"]),
            "transactions": sorted(tx, key=lambda x: (x["date"], x["filed"]), reverse=True),
            "trades": [trade_json(t) for t in sorted(trades_by_ticker[ticker], key=lambda t: t["buy_date"], reverse=True)],
        }
    listing.sort(key=lambda c: (c["score"] or -1, c["buyers"]), reverse=True)
    pages["companies"] = listing

    # --- Filings ---
    by_doc = defaultdict(list)
    for r in raw:
        by_doc[r.doc_id].append(r)
    index = []
    for f in filings:
        row = {"doc": f.doc_id, "filer": f.filer_id, "name": name(f.filer_id), "chamber": f.chamber, "filed": f.filing_date, "status": f.status,
               "rows": len(by_doc[f.doc_id]), "unread": f.unread_rows, "url": f.source_pdf_url}
        index.append(row)
        if f.status != "parsed":
            continue
        p = filers[f.filer_id]
        pages[f"filings/{f.doc_id}"] = {**row, "parser": f.parser, "records": [{
            "filer_name": p.name, "chamber": p.chamber, "party": p.party, "committee_assignments": [c["name"] for c in json.loads(p.committees)],
            "ticker": r.ticker, "asset_name": r.asset_name, "asset_type": r.asset_type, "transaction_type": r.transaction_type,
            "transaction_date": r.transaction_date, "filing_date": f.filing_date, "reporting_lag_days": r.reporting_lag_days,
            "amount_range_min": r.amount_range_min, "amount_range_max": r.amount_range_max, "owner": r.owner, "account": r.account,
            "description": r.description, "filing_status": r.filing_status, "source_pdf_url": f.source_pdf_url} for r in by_doc[f.doc_id]]}
    pages["filings"] = index

    # --- Macro and model ---
    now = raw_by_week[max(raw_by_week)]
    pages["macro"] = {
        "score": round(macro_points.values[-1], 1) if macro_points.values else None,
        "history": [[d, round(v, 1)] for d, v in zip(macro_points.days, macro_points.values)],
        "ten_year": fred["DGS10"].at(today) if "DGS10" in fred else None,
        "readings": [{"key": r.key, "label": r.label, "unit": r.unit, "why": r.why, "bearish": r.bearish, "bullish": r.bullish,
                      "value": None if now[r.key] is None else round(now[r.key], 2),
                      "score": None if now[r.key] is None else round(macro.score_reading(r, now[r.key]), 1)} for r in macro.READINGS],
        "unavailable": macro.UNAVAILABLE,
    }
    pages["model"] = {**model, "weights": conviction.WEIGHTS}

    # --- Dashboard ---
    ranked = sorted((p for p in politicians if p["scored_trades"] >= 10), key=lambda p: p["shrunk_alpha"], reverse=True)
    brief = lambda t: {"ticker": t, "name": company(t), "score": forecasts[t]["score"], "buyers": [{"id": b, "name": name(b)} for b in forecasts[t]["buyers"]],
                       "sellers": len(forecasts[t]["sellers"]), "last_buy": forecasts[t]["last_buy"], "last_filed": forecasts[t]["last_filed"],
                       "horizons": forecasts[t]["horizons"], "flags": len(forecasts[t]["flags"])}
    fresh = [t for t, f in forecasts.items() if f["last_filed"] >= today - timedelta(days=60)]
    clusters = sorted((t for t in fresh if len(forecasts[t]["buyers"]) >= 2 and forecasts[t]["last_buy"] >= today - timedelta(days=90)), key=lambda t: (len(forecasts[t]["buyers"]), forecasts[t]["score"]), reverse=True)
    pages["dashboard"] = {
        "macro_score": pages["macro"]["score"], "clusters": [brief(t) for t in clusters], "leaders": ranked[:8],
        "conviction": [brief(t) for t in sorted(fresh, key=lambda t: forecasts[t]["score"], reverse=True)[:12]],
        "latest": _latest([j for v in tx_by_ticker.values() for j in v if j["type"] == "Purchase" and j["lag"] >= 0]),
    }
    stock_rows = [t for v in tx_by_ticker.values() for t in v]
    pages["meta"] = {
        "generated": datetime.now(UTC).isoformat(timespec="seconds"), "as_of": today, "demo": demo, "filings": len(filings),
        "scanned": sum(f.status == "scanned" for f in filings), "failed": sum(f.status == "failed" for f in filings), "transactions": len(raw),
        "chambers": sorted({f.chamber for f in filings}), "first_filing": min((f.filing_date for f in filings), default=None),
        "tickers": len(tx_by_ticker), "tickers_priced": sum(t in prices for t in tx_by_ticker),
        "stock_rows": len(stock_rows), "stock_rows_priced": sum(t["ticker"] in prices for t in stock_rows),
        "closed": sum(t["sell_date"] is not None for t in trades), "open": sum(t["sell_date"] is None for t in trades),
        "sales_without_purchase": len(unmatched),
    }
    return pages


def price_payload(conn: Connection, ticker: str) -> dict:
    p = db.prices.c
    rows = conn.execute(select(p.day, p.open, p.high, p.low, p.close).where(p.ticker == ticker).order_by(p.day)).all()
    r2 = lambda v, c: round(v if v is not None else c, 2 if c >= 5 else 4)
    return {"day": [r.day for r in rows], **{k: [r2(getattr(r, k), r.close) for r in rows] for k in ("open", "high", "low", "close")}}
