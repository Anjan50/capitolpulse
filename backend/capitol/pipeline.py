"""Command line entry point: python -m capitol.pipeline <refresh|compute|export|demo|schema>"""
import argparse
import logging
import re
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, timedelta

import httpx
from sqlalchemy import delete, func, insert, select, update

from . import compute, config, db, sources
from .engine.fifo import EQUITY
from .engine.macro import FRED
from .parser import NoTextLayer, parse_ptr
from .schemas import ParsedFiling

log = logging.getLogger("capitol")
WORKERS = 4  # stay polite to free public services


def _parse(job: tuple[str, bytes]) -> tuple[str, ParsedFiling | None, str]:
    doc_id, data = job
    try:
        return doc_id, parse_ptr(data), "parsed"
    except NoTextLayer:
        return doc_id, None, "scanned"
    except Exception as e:  # one malformed PDF must not stop the run; it is recorded as failed
        return doc_id, None, f"failed: {e!r}"[:300]


def filer_row(members, x: dict, chamber: str) -> dict:
    m = members.match(x["first"], x["last"], x.get("state_district", "")) if members and x.get("state_district") else None
    seat = x.get("state_district")
    if m:
        return {"id": m["id"], "name": m["name"], "chamber": chamber, "party": m["party"], "state_district": seat,
                "committees": sources.dumps(members.committees.get(m["id"], []))}
    name = " ".join(filter(None, [x["first"], x["last"], x.get("suffix")]))
    slug = re.sub(r"[^a-z0-9]+", "-", f"{name} {seat or chamber}".lower()).strip("-")
    return {"id": slug, "name": name, "chamber": chamber, "party": None, "state_district": seat, "committees": "[]"}


def save_filer(conn, row: dict) -> None:
    if conn.execute(select(db.filers.c.id).where(db.filers.c.id == row["id"])).first():
        conn.execute(update(db.filers).where(db.filers.c.id == row["id"]).values(**row))
    else:
        conn.execute(insert(db.filers).values(**row))


def save_filing(conn, doc_id: str, filer_id: str, chamber: str, filed: date, url: str, status: str, parser: str | None, parsed: ParsedFiling | None) -> None:
    conn.execute(delete(db.transactions).where(db.transactions.c.doc_id == doc_id))
    conn.execute(delete(db.filings).where(db.filings.c.doc_id == doc_id))
    conn.execute(insert(db.filings).values(doc_id=doc_id, filer_id=filer_id, chamber=chamber, filing_date=filed, source_pdf_url=url,
                                           status=status, parser=parser, unread_rows=parsed.unread_rows if parsed else 0))
    if parsed:
        db.bulk_insert(conn, db.transactions, [
            {"doc_id": doc_id, "row_no": i, "reporting_lag_days": (filed - t.transaction_date).days, **t.model_dump()}
            for i, t in enumerate(parsed.transactions, 1)])


def sync_house(eng, http, members) -> None:
    index = [x for y in range(config.FIRST_YEAR, date.today().year + 1) for x in sources.house_index(http, y)]
    with eng.begin() as conn:
        for row in {r["id"]: r for r in (filer_row(members, x, "House") for x in index)}.values():
            save_filer(conn, row)
        done = {d for d, s in conn.execute(select(db.filings.c.doc_id, db.filings.c.status))
                if s == "parsed" or (s == "scanned" and not config.ENABLE_VISION)}
    todo = {x["doc_id"]: x for x in index if x["doc_id"] not in done}
    log.info("House: %d filings listed, %d new", len(index), len(todo))

    def fetch(x):
        if not sources.is_electronic(x["doc_id"]) and not config.ENABLE_VISION:
            return x["doc_id"], None
        try:
            return x["doc_id"], sources.filing_pdf(http, x["doc_id"], x["url"])
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Could not download %s: %s", x["doc_id"], e)
            return x["doc_id"], b""

    with ThreadPoolExecutor(WORKERS) as pool:
        files = dict(pool.map(fetch, todo.values()))
    results = {d: (None, "scanned") for d, b in files.items() if b is None}
    jobs = [(d, b) for d, b in files.items() if b]
    if jobs:
        with ProcessPoolExecutor() as pool:
            results.update({d: (p, s) for d, p, s in pool.map(_parse, jobs, chunksize=8)})
    with eng.begin() as conn:
        for d, (parsed, status) in results.items():
            x, parser = todo[d], "text" if parsed else None
            if status == "scanned" and config.ENABLE_VISION and files.get(d):
                from .vision import VisionFailed, parse_scan
                try:
                    parsed, status, parser = parse_scan(files[d]), "parsed", "vision"
                except VisionFailed as e:
                    log.warning("Vision could not read %s: %s", d, e)
            if status.startswith("failed"):
                log.warning("%s %s", d, status)
            save_filing(conn, d, filer_row(members, x, "House")["id"], "House", x["filing_date"], x["url"], status.split(":")[0], parser, parsed)
    log.info("House: %s", dict(Counter(s.split(":")[0] for _, s in results.values())))


def sync_senate(eng, http, members) -> None:
    from .senate_parser import parse_senate

    index = sources.senate_index(http, date(config.FIRST_YEAR, 1, 1))
    by_name = {(sources._fold(p["last"]), sources._fold(p["name"])[:3]): p for p in members.people if any(d is None for _, d in p["seats"])}
    with eng.connect() as conn:
        done = set(conn.scalars(select(db.filings.c.doc_id).where(db.filings.c.chamber == "Senate")))
    for x in index:
        if x["doc_id"] in done:
            continue
        m = by_name.get((sources._fold(x["last"]), sources._fold(x["first"])[:3]))
        row = ({"id": m["id"], "name": m["name"], "chamber": "Senate", "party": m["party"], "state_district": next(s for s, d in m["seats"] if d is None),
                "committees": sources.dumps(members.committees.get(m["id"], []))} if m else filer_row(None, x, "Senate"))
        parsed = None if x["paper"] else parse_senate(http.get(x["url"]).text, x["doc_id"])
        with eng.begin() as conn:
            save_filer(conn, row)
            save_filing(conn, x["doc_id"], row["id"], "Senate", x["filing_date"], x["url"], "scanned" if x["paper"] else "parsed",
                        None if x["paper"] else "senate", parsed)
        time.sleep(0.5)


def _each(items, fn, what: str):
    """Run fn over items with a few threads; log failures and carry on."""
    def safe(x):
        for wait in (2, 10, None):
            try:
                return x, fn(x)
            except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
                if wait is None:
                    log.warning("%s failed for %s: %r", what, x, e)
                    return x, None
                time.sleep(wait)
    with ThreadPoolExecutor(WORKERS) as pool:
        yield from (r for r in pool.map(safe, items) if r[1] is not None)


def sync_prices(eng, http) -> None:
    t, p = db.transactions.c, db.prices.c
    with eng.begin() as conn:
        tickers = {sources.current_ticker(x) for x in conn.scalars(select(t.ticker).where(t.ticker.is_not(None), t.asset_type.in_(EQUITY)).distinct())}
        known = {c.ticker: c for c in conn.execute(select(db.companies))}
        db.bulk_insert(conn, db.companies, [{"ticker": x, "priced": False} for x in sorted(tickers - known.keys())])
        last = dict(conn.execute(select(p.ticker, func.max(p.day)).group_by(p.ticker)).all())
    today, n = date.today(), 0

    def fetch(x):
        if x in last and (today - last[x]).days < 20:
            _, rows = sources.price_history(http, x, str(last[x] - timedelta(days=6)))
            with eng.connect() as conn:
                old = dict(conn.execute(select(p.day, p.adj_close).where(p.ticker == x, p.day >= last[x] - timedelta(days=6), p.day < last[x])).all())
            # Unchanged adjusted prices mean no split or dividend since, so appending is safe.
            if rows and old and all(abs(r["adj_close"] / old[r["day"]] - 1) < 1e-4 for r in rows if r["day"] in old):
                return None, [r for r in rows if r["day"] >= last[x]], last[x]
        return *sources.price_history(http, x, config.PRICE_START), None

    for x, (name, rows, since) in _each(sorted(tickers | {"SPY", "HG=F", "GC=F"}), fetch, "Prices"):
        if not rows:
            continue
        with eng.begin() as conn:
            db.replace_all(conn, db.prices, rows, p.ticker == x, *([p.day >= since] if since else []))
            values = {"priced": True, **({"name": name} if name else {})}
            conn.execute(update(db.companies).where(db.companies.c.ticker == x).values(**values))
        n += 1
    log.info("Prices: %d of %d symbols", n, len(tickers) + 3)


def sync_companies(eng, http) -> None:
    c, today = db.companies.c, date.today()
    with eng.connect() as conn:
        rows = conn.execute(select(db.companies).where(c.priced)).all()
    stale = lambda d, days: d is None or (today - d).days > days
    for x, prof in _each([r.ticker for r in rows if stale(r.profile_checked, 90)], lambda x: sources.company_profile(http, x), "Profile"):
        with eng.begin() as conn:
            conn.execute(update(db.companies).where(c.ticker == x).values(profile_checked=today, **{k: v for k, v in prof.items() if v}))
    for x, fund in _each([r.ticker for r in rows if stale(r.fundamentals_checked, 14)], lambda x: sources.company_fundamentals(http, x), "Fundamentals"):
        with eng.begin() as conn:
            if fund:  # keep older periods the source no longer returns
                f = db.fundamentals.c
                for q in fund:
                    conn.execute(delete(db.fundamentals).where(f.ticker == x, f.period == q["period"], f.period_end == q["period_end"]))
                db.bulk_insert(conn, db.fundamentals, fund)
            conn.execute(update(db.companies).where(c.ticker == x).values(fundamentals_checked=today))


def sync_macro(eng, http) -> None:
    for s, rows in _each(FRED, lambda s: sources.fred_series(http, s, config.PRICE_START), "FRED"):
        if rows:
            with eng.begin() as conn:
                db.replace_all(conn, db.macro_points, rows, db.macro_points.c.series == s)


def is_demo(eng) -> bool | None:
    """True for demo data, False for real filings, None for an empty database."""
    with eng.connect() as conn:
        kinds = set(conn.scalars(select(db.filings.c.parser == "demo").where(db.filings.c.parser.is_not(None)).distinct()))
    return None if not kinds else kinds == {True}


def refresh(eng) -> None:
    if is_demo(eng):  # invented trades must never sit beside real ones
        log.info("Clearing demo data")
        with eng.begin() as conn:
            for table in reversed(db.metadata.sorted_tables):
                conn.execute(delete(table))
    with sources.client() as http:
        members = sources.Members(http)
        sync_house(eng, http, members)
        if config.SENATE_TERMS_ACCEPTED:
            sync_senate(eng, http, members)
        with ThreadPoolExecutor(1) as side:
            macro = side.submit(sync_macro, eng, http) if eng.dialect.name != "sqlite" else None
            sync_prices(eng, http)
            if macro:
                macro.result()
        if eng.dialect.name == "sqlite":  # one writer at a time
            sync_macro(eng, http)
        sync_companies(eng, http)


def export(eng) -> None:
    """Write every page's data as static JSON so the site can be hosted without a server."""
    import shutil

    out = config.EXPORT_DIR
    if out.exists() and any(out.iterdir()):
        if not (out / "meta.json").exists():
            raise SystemExit(f"{out} is not empty and does not hold a previous export; refusing to replace it")
        shutil.rmtree(out)
    with eng.connect() as conn:
        pages = conn.execute(select(db.views)).all()
        for folder in {(out / v.path).parent for v in pages}:
            folder.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda v: (out / f"{v.path}.json").write_text(v.body, encoding="utf-8"), pages))
        priced = conn.scalars(select(db.companies.c.ticker).where(db.companies.c.priced)).all()
        (out / "prices").mkdir(parents=True, exist_ok=True)
        for t in priced:
            (out / "prices" / f"{t}.json").write_text(sources.dumps(compute.price_payload(conn, t)), encoding="utf-8")
    log.info("Exported %d pages and %d price files to %s", len(pages), len(priced), out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["refresh", "compute", "export", "demo", "schema"])
    cmd = ap.parse_args().command
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if cmd == "schema":
        (config.ROOT / "schema.sql").write_text(db.postgres_ddl(), encoding="utf-8", newline="\n")
        return
    eng = db.engine()
    if cmd == "demo":
        from .demo import seed
        if is_demo(eng) is False:
            raise SystemExit("This database holds real filings. Point DATABASE_URL at another database for the demo.")
        seed(eng)
    if cmd == "refresh":
        refresh(eng)
    if cmd in ("refresh", "compute"):
        log.info("Computed: %s", compute.run(eng))
    if cmd in ("demo", "export"):
        export(eng)


if __name__ == "__main__":
    main()
