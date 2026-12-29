"""Offline demo data: invented lawmakers, invented companies, random-walk prices.

Nothing here refers to a real person or security. Attributing made-up trades to
real politicians would be false, so the demo never does. The site shows a banner
whenever this data is loaded.
"""
import json
from datetime import date, timedelta

import numpy as np
from sqlalchemy import delete

from . import compute, db

FIRST = "Avery Blake Casey Devon Ellis Finley Harper Jordan Kendall Logan Morgan Quinn Reese Rowan Sawyer Taylor".split()
SECTORS = [("Technology", "Semiconductors"), ("Healthcare", "Biotechnology"), ("Energy", "Oil & Gas Integrated"),
           ("Industrials", "Aerospace & Defense"), ("Financial Services", "Banks - Diversified"), ("Consumer Defensive", "Packaged Foods")]
COMMITTEES = [("HSAS", "House Committee on Armed Services"), ("HSBA", "House Committee on Financial Services"),
              ("HSIF", "House Committee on Energy and Commerce"), ("HSAG", "House Committee on Agriculture")]
RANGES = [(1001, 15000), (15001, 50000), (50001, 100000), (100001, 250000)]


def seed(eng, today: date | None = None) -> dict:
    today, rng = today or date.today(), np.random.default_rng(11)
    start = today - timedelta(days=4 * 365)
    days = [d for i in range((today - start).days + 1) if (d := start + timedelta(days=i)).weekday() < 5]
    tickers = [f"DEMO{chr(65 + i)}" for i in range(26)]
    filers = [{"id": f"demo-{i}", "name": f"{n} Example", "chamber": "House", "party": ["Democrat", "Republican"][i % 2],
               "state_district": f"ZZ{i + 1:02d}", "committees": json.dumps([dict(zip(("code", "name"), COMMITTEES[i % 4]))])} for i, n in enumerate(FIRST)]
    market = rng.normal(0.0004, 0.009, len(days))
    prices, funda = [], []
    for t in [*tickers, "SPY", "HG=F", "GC=F"]:
        own = 0 if t == "SPY" else rng.normal(0.0001, 0.015, len(days))
        close = rng.uniform(20, 300) * np.exp(np.cumsum(market + own))
        for d, c, w in zip(days, close, rng.uniform(0.002, 0.02, (len(days), 3))):
            prices.append({"ticker": t, "day": d, "open": c * (1 + w[2] - 0.011), "high": c * (1 + w[0] + 0.01), "low": c * (1 - w[1] - 0.01), "close": c, "adj_close": c})
    for t in tickers:
        rev, g = rng.uniform(1e9, 4e10), rng.normal(0.08, 0.12)
        for back in range(20, 0, -1):
            end, r = today - timedelta(days=30 + 91 * back), rev * (1 + g) ** ((20 - back) / 4)
            row = {"ticker": t, "revenue": r / 4, "net_income": r / 4 * 0.12, "free_cash_flow": r / 4 * 0.1, "diluted_eps": r / 4e10, "period_end": end}
            if back <= 8:
                funda.append({**row, "period": "Q"})
            if back % 4 == 1:
                funda.append({**row, "period": "A", "revenue": r, "net_income": r * 0.12, "free_cash_flow": r * 0.1, "diluted_eps": r / 1e10})
    filings, txs = [], []
    for i in range(520):
        f, filed = filers[rng.integers(len(filers))], start + timedelta(days=int(rng.integers(120, 4 * 365)))
        doc = f"DEMO-{i:04d}"
        filings.append({"doc_id": doc, "filer_id": f["id"], "chamber": "House", "filing_date": filed, "source_pdf_url": "", "status": "parsed", "parser": "demo", "unread_rows": 0})
        for n in range(1, int(rng.integers(2, 6))):
            lag, (lo, hi) = int(rng.integers(5, 50)), RANGES[rng.choice(4, p=[0.7, 0.18, 0.08, 0.04])]
            t = tickers[min(25, int(rng.exponential(8)))]
            txs.append({"doc_id": doc, "row_no": n, "owner": "Self", "asset_name": f"{t} Demo Company", "ticker": t, "asset_type": "ST",
                        "transaction_type": str(rng.choice(["Purchase", "Sale", "Sale Partial"], p=[0.6, 0.2, 0.2])), "transaction_date": filed - timedelta(days=lag),
                        "reporting_lag_days": lag, "amount_range_min": lo, "amount_range_max": hi, "account": None, "description": None, "filing_status": "New"})
    macro, level = [], {"T10Y2Y": (0.4, 0.02), "DFII10": (1.9, 0.02), "DGS10": (4.2, 0.02), "BAMLH0A0HYM2": (3.6, 0.03), "DRTSCILM": (8, 1),
                        "GACDFSA066MSFRBPHI": (4, 3), "GACDISA066MSFRBNY": (3, 3), "VIXCLS": (17, 0.5)}
    for s, (base, step) in level.items():
        x = base
        for d in days[::5]:
            x += 0.1 * (base - x) + rng.normal(0, step)
            macro.append({"series": s, "day": d, "value": float(x)})
    with eng.begin() as conn:
        for table in reversed(db.metadata.sorted_tables):
            conn.execute(delete(table))
        db.bulk_insert(conn, db.filers, filers)
        db.bulk_insert(conn, db.companies, [{"ticker": t, "name": f"{t} Demo Company", "sector": SECTORS[i % 6][0], "industry": SECTORS[i % 6][1], "priced": True} for i, t in enumerate(tickers)])
        db.bulk_insert(conn, db.filings, filings)
        db.bulk_insert(conn, db.transactions, txs)
        db.bulk_insert(conn, db.prices, prices)
        db.bulk_insert(conn, db.fundamentals, funda)
        db.bulk_insert(conn, db.macro_points, macro)
    return compute.run(eng, today, demo=True)
