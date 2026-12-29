"""Tables. SQLite for local use, PostgreSQL in Docker; `schema.sql` is generated from here."""
from collections.abc import Iterable

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer, MetaData, String, Table, Text, create_engine,
    delete, false, insert,
)
from sqlalchemy.engine import Connection, Engine

from . import config

metadata = MetaData()

filers = Table(
    "filers", metadata,
    Column("id", String(80), primary_key=True),  # Bioguide id when matched, else a slug
    Column("name", String(160), nullable=False),
    Column("chamber", String(8), nullable=False),
    Column("party", String(40)),
    Column("state_district", String(8)),
    Column("committees", Text, nullable=False, server_default="[]"),  # JSON list of {code, name}
)
filings = Table(
    "filings", metadata,
    Column("doc_id", String(64), primary_key=True),
    Column("filer_id", ForeignKey("filers.id"), nullable=False, index=True),
    Column("chamber", String(8), nullable=False),
    Column("filing_date", Date, nullable=False, index=True),
    Column("source_pdf_url", Text, nullable=False),
    # parsed | scanned (needs vision or a person) | failed
    Column("status", String(12), nullable=False),
    Column("parser", String(16)),
    Column("unread_rows", Integer, nullable=False, server_default="0"),
)
transactions = Table(
    "transactions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("doc_id", ForeignKey("filings.doc_id", ondelete="CASCADE"), nullable=False, index=True),
    Column("row_no", Integer, nullable=False),
    Column("owner", String(12), nullable=False),
    Column("asset_name", Text, nullable=False),
    Column("ticker", String(16), index=True),
    Column("asset_type", String(4)),
    Column("transaction_type", String(16), nullable=False),
    Column("transaction_date", Date, nullable=False),
    Column("reporting_lag_days", Integer, nullable=False),
    Column("amount_range_min", Integer, nullable=False),
    Column("amount_range_max", Integer),
    Column("account", Text),
    Column("description", Text),
    Column("filing_status", String(16)),
)
companies = Table(
    "companies", metadata,
    Column("ticker", String(16), primary_key=True),
    Column("name", Text),
    Column("sector", String(80)),
    Column("industry", String(120)),
    Column("priced", Boolean, nullable=False, server_default=false()),
    Column("profile_checked", Date),
    Column("fundamentals_checked", Date),
)
prices = Table(
    "prices", metadata,
    Column("ticker", String(16), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("open", Float), Column("high", Float), Column("low", Float), Column("close", Float),
    Column("adj_close", Float, nullable=False),
)
fundamentals = Table(
    "fundamentals", metadata,
    Column("ticker", String(16), primary_key=True),
    Column("period_end", Date, primary_key=True),
    Column("period", String(2), primary_key=True),  # Q or A
    Column("revenue", Float), Column("net_income", Float), Column("free_cash_flow", Float), Column("diluted_eps", Float),
)
macro_points = Table(
    "macro_points", metadata,
    Column("series", String(32), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("value", Float, nullable=False),
)
trades = Table(
    "trades", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("filer_id", ForeignKey("filers.id"), nullable=False, index=True),
    Column("ticker", String(16), nullable=False, index=True),
    Column("owner", String(12), nullable=False),
    Column("buy_transaction_id", Integer, nullable=False),
    Column("sell_transaction_id", Integer),  # NULL while the position is open
    Column("buy_date", Date, nullable=False), Column("buy_filed", Date, nullable=False),
    Column("sell_date", Date), Column("sell_filed", Date),
    Column("est_shares", Float, nullable=False), Column("est_cost", Float, nullable=False),
    Column("holding_days", Integer, nullable=False),
    Column("return_pct", Float), Column("spy_return_pct", Float), Column("alpha_pct", Float),
    # The same, but bought at the first close after the public filing.
    Column("actionable_return_pct", Float), Column("actionable_alpha_pct", Float),
)
forecasts = Table(
    "forecasts", metadata,
    Column("ticker", String(16), primary_key=True),
    Column("as_of", Date, primary_key=True),
    Column("score", Float, nullable=False),
    Column("detail", Text, nullable=False),  # JSON: components, horizons, flags
)
# Finished JSON documents, one per page or list, so the API and the static export serve the same thing.
views = Table("views", metadata, Column("path", String(200), primary_key=True), Column("body", Text, nullable=False))
kv = Table("meta", metadata, Column("key", String(40), primary_key=True), Column("value", Text), Column("updated", DateTime))
Index("ix_transactions_ticker_date", transactions.c.ticker, transactions.c.transaction_date)


def engine(url: str | None = None) -> Engine:
    url = url or config.DATABASE_URL
    if url.startswith("sqlite:///"):
        config.DATA.mkdir(parents=True, exist_ok=True)
    eng = create_engine(url)
    metadata.create_all(eng)
    return eng


def bulk_insert(conn: Connection, table: Table, rows: Iterable[dict]) -> None:
    rows = list(rows)
    if rows:
        conn.execute(insert(table), rows)


def replace_all(conn: Connection, table: Table, rows: Iterable[dict], *where) -> None:
    conn.execute(delete(table).where(*where) if where else delete(table))
    bulk_insert(conn, table, rows)


def postgres_ddl() -> str:
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateIndex, CreateTable

    out = ["-- Generated by `python -m capitol.pipeline schema`. Edit capitol/db.py instead.\n"]
    for t in metadata.sorted_tables:
        out.append(str(CreateTable(t).compile(dialect=postgresql.dialect())).strip() + ";\n")
        out += [str(CreateIndex(i).compile(dialect=postgresql.dialect())) + ";\n" for i in sorted(t.indexes, key=lambda i: i.name)]
    return "\n".join(out)
