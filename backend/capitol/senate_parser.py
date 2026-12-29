"""Parser for electronic Senate PTR pages, which are HTML tables rather than PDFs."""
import re
from datetime import datetime
from html import unescape

from .schemas import ParsedFiling, ParsedTransaction

_TYPES = {"Purchase": "Purchase", "Sale (Full)": "Sale", "Sale (Partial)": "Sale Partial", "Sale": "Sale", "Exchange": "Exchange"}
_OWNERS = {"Self": "Self", "Spouse": "Spouse", "Joint": "Joint", "Child": "Dependent", "Dependent": "Dependent"}
_ASSETS = {"Stock": "ST", "Stock Option": "OP", "Corporate Bond": "CS", "Municipal Security": "GS"}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html))).strip()


def parse_senate(html: str, doc_id: str) -> ParsedFiling:
    rows, unread = [], 0
    body = re.search(r"<tbody>(.*?)</tbody>", html, re.S)
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body[1] if body else "", re.S):
        c = [_text(td) for td in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        amounts = [int(a.replace(",", "")) for a in re.findall(r"\$([\d,]+)", c[7])] if len(c) >= 8 else []
        if len(c) < 8 or c[6] not in _TYPES or not amounts:
            unread += 1
            continue
        ticker = c[3] if re.fullmatch(r"[A-Z]{1,5}([.-][A-Z])?", c[3]) else None
        rows.append(ParsedTransaction(
            owner=_OWNERS.get(c[2], "Self"), asset_name=c[4] or "Unknown", ticker=ticker.replace(".", "-") if ticker else None,
            asset_type=_ASSETS.get(c[5], "OT"), transaction_type=_TYPES[c[6]],
            transaction_date=datetime.strptime(c[1], "%m/%d/%Y").date(), amount_range_min=amounts[0],
            amount_range_max=amounts[1] if len(amounts) > 1 else None, account=None,
            description=c[8] if len(c) > 8 and c[8] not in ("--", "") else None, filing_status="New",
        ))
    return ParsedFiling(doc_id=doc_id, filer_name=None, state_district=None, signed_date=None, transactions=rows, unread_rows=unread)
