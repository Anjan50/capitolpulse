"""Deterministic parser for electronically filed House PTR PDFs.

These PDFs carry a text layer with one regular layout, so no OCR or model is
needed. Each transaction is a "core" line (type, two dates, amount) with the
asset name wrapped above-left of it onto following lines, then labelled detail
lines. The labels are set in a small-caps font whose lower-case glyphs extract
as NUL characters, which makes them easy to recognise.
"""
import io
import re
from datetime import date, datetime

import pdfplumber

from .schemas import ParsedFiling, ParsedTransaction

OWNERS = {"SP": "Spouse", "JT": "Joint", "DC": "Dependent"}
TYPES = {"P": "Purchase", "S": "Sale", "S (partial)": "Sale Partial", "E": "Exchange"}

_CORE = re.compile(
    r"^(?P<left>.*?)\s*\b(?P<type>P|S \(partial\)|S|E) "
    r"(?P<tx>\d{2}/\d{2}/\d{4}) (?P<notified>\d{2}/\d{2}/\d{4}) (?P<amount>(?:Spouse/DC )?Over(?: \$[\d,.]+)?|\$[\d,.]+(?: ?-)?(?: ?\$[\d,.]+)?)\s*$"
)
_TWO_DATES = re.compile(r"\d{2}/\d{2}/\d{4} \d{2}/\d{2}/\d{4}")
_LEAD = re.compile(r"^(?:\d{6,}\s+)?(?:(SP|JT|DC)\b\s*)?")
_TICKER = re.compile(r"\(([A-Z]{1,5}(?:[.$/-][A-Z]{1,2})?)\)")
_ASSET_TYPE = re.compile(r"\[([A-Z0-9]{2})\]")
_LABEL = re.compile(r"^([A-Z])\x00+(?: ([A-Z])\x00+)?\s*:\s*(.*)$")
_TAIL_AMOUNT = re.compile(r"\s*\$([\d,]+)\s*$")
_HEADER = re.compile(r"^(ID Owner Asset|Type Date Gains|\$200\?|Type Date$|Gains >)")


class NoTextLayer(ValueError):
    """The PDF is a scan; it needs the vision parser."""


def _money(s: str) -> int:
    return int(float(s.replace(",", "").replace("$", "")))


def _mdY(s: str) -> date:
    return datetime.strptime(s, "%m/%d/%Y").date()


def pdf_lines(data: bytes) -> list[str]:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return [ln.strip() for page in pdf.pages for ln in (page.extract_text() or "").split("\n")]


def parse_ptr(data: bytes) -> ParsedFiling:
    lines = pdf_lines(data)
    if sum(len(x) for x in lines) < 100:
        raise NoTextLayer("no text layer")
    return parse_lines(lines)


def parse_lines(lines: list[str]) -> ParsedFiling:
    def find(pattern: str) -> str | None:
        return next((m.group(1).strip() for ln in lines if (m := re.search(pattern, ln))), None)

    signed = find(r"Digitally Signed:.*?(\d{2}/\d{2}/\d{4})")
    rows: list[dict] = []
    cur: dict | None = None
    in_details = False
    unread = 0  # lines that look like a transaction but did not match _CORE

    for ln in lines:
        if not ln or _HEADER.match(ln) or ln.startswith("Filing ID #"):
            continue
        if ln.startswith("* For the complete list"):
            break
        core = _CORE.match(ln)
        if core:
            cur = {
                "name": [core["left"]], "type": core["type"], "tx": core["tx"],
                "amount": core["amount"], "details": {}, "last": None,
            }
            rows.append(cur)
            in_details = False
            continue
        if not in_details and _TWO_DATES.search(ln):
            unread += 1
            continue
        if cur is None:
            continue
        label = _LABEL.match(ln)
        if label:
            in_details = True
            key = label[1] + (label[2] or "")
            cur["details"][key] = label[3].strip()
            cur["last"] = key
            continue
        if "\x00" in ln:  # section heading
            continue
        if not in_details:
            amt = _TAIL_AMOUNT.search(ln)
            if amt and cur["amount"].endswith(("-", "Over")):
                cur["amount"] += f" ${amt[1]}"
                ln = ln[: amt.start()]
            if ln:
                cur["name"].append(ln)
        elif cur["last"]:
            cur["details"][cur["last"]] += " " + ln

    return ParsedFiling(
        doc_id=find(r"Filing ID #(\d+)"),
        filer_name=find(r"^Name:\s*(.+)$"),
        state_district=find(r"^State/District:\s*(\w+)"),
        signed_date=_mdY(signed) if signed else None,
        transactions=[_row(r) for r in rows],
        unread_rows=unread,
    )


def _row(r: dict) -> ParsedTransaction:
    text = " ".join(x for x in r["name"] if x).strip()
    lead = _LEAD.match(text)
    owner = OWNERS.get(lead[1] or "", "Self")
    text = text[lead.end():].strip()
    kind = _ASSET_TYPE.findall(text)
    # A name can hold several bracketed words; the ticker is the last one before [XX].
    tickers = _TICKER.findall(text.split("[")[0] if kind else text)
    amounts = re.findall(r"\$([\d,.]+)", r["amount"])
    over = "Over" in r["amount"]
    lo = _money(amounts[0])
    d = r["details"]
    return ParsedTransaction(
        owner=owner,
        asset_name=re.sub(r"\s*(\([A-Z.$/-]{1,8}\))?\s*\[[A-Z0-9]{2}\]\s*$", "", text).strip() or text or "Unknown",
        ticker=tickers[-1].replace("/", "-").replace(".", "-") if tickers else None,
        asset_type=kind[-1] if kind else None,
        transaction_type=TYPES[r["type"]],
        transaction_date=_mdY(r["tx"]),
        amount_range_min=lo,
        amount_range_max=None if over else (_money(amounts[1]) if len(amounts) > 1 else lo),
        account=d.get("SO"),
        description=d.get("D"),
        filing_status=d.get("FS"),
    )
