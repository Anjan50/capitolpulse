from datetime import date
from pathlib import Path

import httpx
import pytest

from capitol import sources
from capitol.parser import parse_lines, parse_ptr
from capitol.senate_parser import parse_senate
from capitol.sources import senate_index_row, yahoo_symbol

FIX = Path(__file__).parent / "fixtures"
HEAD = ["Filing ID #20000001", "Name: Hon. Avery Example", "State/District: ZZ01", "ID Owner Asset Transaction Date Notification Amount Cap."]
STATUS = "F\0\0\0\0\0 S\0\0\0\0\0: New"


def test_real_filing_with_wrapped_names_and_amounts():
    p = parse_ptr((FIX / "20034815.pdf").read_bytes())
    assert (p.doc_id, p.state_district, p.signed_date, p.unread_rows) == ("20034815", "FL02", date(2026, 6, 23), 0)
    a = p.transactions[0]
    assert a.asset_name.startswith("AT&T Inc. Depositary Shares") and a.asset_name.endswith("Series A")
    assert (a.ticker, a.asset_type, a.transaction_type, a.account) == ("T$A", "ST", "Sale", "IRA #3")
    assert (a.amount_range_min, a.amount_range_max) == (15001, 50000)
    assert p.transactions[1].ticker is None and p.transactions[1].description == "Preferred Stock"


def test_real_filing_with_over_one_million_wrapping():
    p = parse_ptr((FIX / "20024369.pdf").read_bytes())
    assert len(p.transactions) == 6 and p.unread_rows == 0
    assert (p.transactions[1].amount_range_min, p.transactions[1].amount_range_max) == (1000000, None)


@pytest.mark.parametrize("lead,owner", [("SP ", "Spouse"), ("JT ", "Joint"), ("DC ", "Dependent"), ("", "Self")])
def test_owner_codes(lead, owner):
    t = parse_lines([*HEAD, f"{lead}Example Corp (EXM) [ST] S (partial) 01/02/2026 01/03/2026 $1,001 - $15,000", STATUS]).transactions[0]
    assert (t.owner, t.asset_name, t.ticker, t.transaction_type, t.filing_status) == (owner, "Example Corp", "EXM", "Sale Partial", "New")


def test_unreadable_row_is_counted_not_dropped_silently():
    p = parse_lines([*HEAD, "Example Corp (EXM) [ST] Q 01/02/2026 01/03/2026 $1,001 - $15,000"])
    assert p.transactions == [] and p.unread_rows == 1


def test_senate_table():
    row = "<tr><td>1</td><td>03/04/2026</td><td>Spouse</td><td><a>BRK.B</a></td><td>Berkshire &amp; Co</td><td>Stock</td><td>Sale (Partial)</td><td>$1,001 - $15,000</td><td>--</td></tr>"
    p = parse_senate(f"<table><tbody>{row}<tr><td>x</td></tr></tbody></table>", "abc")
    t = p.transactions[0]
    assert (t.ticker, t.asset_name, t.transaction_type, t.owner, p.unread_rows) == ("BRK-B", "Berkshire & Co", "Sale Partial", "Spouse", 1)
    idx = senate_index_row(["Avery", "Example", "Example, Avery (Senator)", '<a href="/search/view/ptr/12ab-34/">PTR</a>', "03/20/2026"])
    assert idx["doc_id"] == "12ab-34" and not idx["paper"]


def test_preferred_share_symbols():
    assert yahoo_symbol("JPM$J") == "JPM-PJ" and yahoo_symbol("BRK-B") == "BRK-B"


@pytest.mark.parametrize("total,expected", [([], [110.0, 121.0]), ([("2025-12-31", 500.0)], [110.0, 121.0])])
def test_revenue_uses_one_definition_for_every_year(total, expected):
    series = {"annualOperatingRevenue": [("2024-12-31", 110.0), ("2025-12-31", 121.0)], "annualTotalRevenue": total}
    body = {"timeseries": {"result": [{"meta": {"type": [k]}, k: [{"asOfDate": d, "reportedValue": {"raw": v}} for d, v in pts]} for k, pts in series.items()]}}
    http = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body)))
    rows = sources.company_fundamentals(http, "X")
    assert [r["revenue"] for r in sorted(rows, key=lambda r: r["period_end"])] == expected
    assert "operating_revenue" not in rows[0]
