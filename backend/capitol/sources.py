"""Connectors for the free public data sources. Each returns plain rows."""
import csv
import io
import json
import re
import zipfile
from datetime import UTC, date, datetime, timedelta

import httpx

from . import config

HOUSE = "https://disclosures-clerk.house.gov/public_disc"
LEGISLATORS = "https://unitedstates.github.io/congress-legislators"
YAHOO = "https://query1.finance.yahoo.com"


def client() -> httpx.Client:
    return httpx.Client(
        timeout=40, follow_redirects=True, headers={"User-Agent": config.USER_AGENT},
        transport=httpx.HTTPTransport(retries=2),
    )


# --- U.S. House ------------------------------------------------------------

def house_index(http: httpx.Client, year: int) -> list[dict]:
    r = http.get(f"{HOUSE}/financial-pdfs/{year}FD.zip")
    r.raise_for_status()
    text = zipfile.ZipFile(io.BytesIO(r.content)).read(f"{year}FD.txt").decode("utf-8-sig")
    out = []
    for row in csv.DictReader(io.StringIO(text), delimiter="\t", quoting=csv.QUOTE_NONE):
        row = {k: (v or "").strip() for k, v in row.items()}
        if row["FilingType"] != "P" or not row["FilingDate"]:
            continue
        out.append({
            "doc_id": row["DocID"], "first": row["First"], "last": row["Last"], "suffix": row["Suffix"],
            "state_district": row["StateDst"], "filing_date": datetime.strptime(row["FilingDate"], "%m/%d/%Y").date(),
            "url": f"{HOUSE}/ptr-pdfs/{year}/{row['DocID']}.pdf",
        })
    return out


def is_electronic(doc_id: str) -> bool:
    """House e-filed reports are numbered 200xxxxx; paper scans use other ranges."""
    return doc_id.startswith("2")


def filing_pdf(http: httpx.Client, doc_id: str, url: str) -> bytes:
    path = config.CACHE / "pdf" / f"{doc_id}.pdf"
    if path.exists():
        return path.read_bytes()
    r = http.get(url)
    r.raise_for_status()
    if not r.content.startswith(b"%PDF"):
        raise ValueError(f"{url} did not return a PDF")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return r.content


# --- Who the filers are ----------------------------------------------------

class Members:
    """Looks up party, Bioguide id and current committees for a filer."""

    def __init__(self, http: httpx.Client):
        def get(name):
            r = http.get(f"{LEGISLATORS}/{name}")
            r.raise_for_status()
            return r
        names = {}
        for c in get("committees-current.json").json():
            names[c["thomas_id"]] = c["name"]
        self.committees: dict[str, list[dict]] = {}
        for code, people in get("committee-membership-current.json").json().items():
            if code in names:  # full committees only, not subcommittees
                for p in people:
                    self.committees.setdefault(p["bioguide"], []).append({"code": code, "name": names[code]})
        self.people = []
        for m in get("legislators-current.json").json():
            seats = {(t["state"], t.get("district")) for t in m["terms"] if t["end"] >= f"{config.FIRST_YEAR}-01-01"}
            self.people.append({
                "id": m["id"]["bioguide"], "name": m["name"].get("official_full") or f"{m['name']['first']} {m['name']['last']}",
                "last": _fold(m["name"]["last"]), "party": m["terms"][-1]["party"], "seats": seats,
            })
        for m in csv.DictReader(io.StringIO(get("legislators-historical.csv").text)):
            self.people.append({
                "id": m["bioguide_id"], "name": m["full_name"] or f"{m['first_name']} {m['last_name']}", "last": _fold(m["last_name"]),
                "party": m["party"], "seats": {(m["state"], int(m["district"]) if m["district"] else None)},
            })

    def match(self, first: str, last: str, state_district: str) -> dict | None:
        state, dist = state_district[:2], state_district[2:]
        seat = (state, int(dist) if dist.isdigit() else None)
        folded = _fold(last)
        same_seat = [p for p in self.people if seat in p["seats"] and (p["last"] == folded or p["last"] in folded or folded in p["last"])]
        if not same_seat:  # redistricting can move a member to another district
            same_seat = [p for p in self.people if p["last"] == folded and any(s == state for s, _ in p["seats"])
                         and _fold(first)[:3] == _fold(p["name"])[:3]]
        return same_seat[0] if same_seat else None


def _fold(s: str) -> str:
    import unicodedata
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


# --- Market data (Yahoo's public chart endpoints; unofficial, no key) -------

# Same company, new ticker. Old filings keep the old symbol; analysis uses the current one.
RENAMED = {"SQ": "XYZ", "MMC": "MRSH", "BK": "BNY", "FI": "FISV", "UTX": "RTX", "ANTM": "ELV", "NLOK": "GEN", "BHGE": "BKR",
           "RDS-A": "SHEL", "RDS-B": "SHEL", "FB": "META"}


def current_ticker(ticker: str | None) -> str | None:
    return RENAMED.get(ticker, ticker)


def yahoo_symbol(ticker: str) -> str:
    return re.sub(r"\$([A-Z])$", r"-P\1", ticker)


def _day(ts: int, offset: int = 0) -> date:
    return datetime.fromtimestamp(ts + offset, UTC).date()


def price_history(http: httpx.Client, ticker: str, start: str) -> tuple[str | None, list[dict]]:
    p1 = int(datetime.fromisoformat(start).replace(tzinfo=UTC).timestamp())
    p2 = int(datetime.now(UTC).timestamp())
    r = http.get(f"{YAHOO}/v8/finance/chart/{yahoo_symbol(ticker)}", params={"period1": p1, "period2": p2, "interval": "1d"})
    if r.status_code in (400, 404):
        return None, []
    r.raise_for_status()
    res = (r.json()["chart"]["result"] or [None])[0]
    if not res or "timestamp" not in res:
        return None, []
    q, off = res["indicators"]["quote"][0], res["meta"].get("gmtoffset", 0)
    adj = res["indicators"].get("adjclose", [{}])[0].get("adjclose") or q["close"]
    rows = {}
    for i, ts in enumerate(res["timestamp"]):
        if q["close"][i] and adj[i] and adj[i] > 0:
            d = _day(ts, off)
            rows[d] = {"ticker": ticker, "day": d, "open": q["open"][i], "high": q["high"][i], "low": q["low"][i],
                       "close": q["close"][i], "adj_close": adj[i]}
    return res["meta"].get("longName") or res["meta"].get("shortName"), list(rows.values())


def company_profile(http: httpx.Client, ticker: str) -> dict:
    sym = yahoo_symbol(ticker)
    r = http.get(f"{YAHOO}/v1/finance/search", params={"q": sym, "quotesCount": 3, "newsCount": 0})
    r.raise_for_status()
    q = next((q for q in r.json().get("quotes", []) if q.get("symbol") == sym), {})
    return {"name": q.get("longname") or q.get("shortname"), "sector": q.get("sector"), "industry": q.get("industry")}


# Yahoo stopped filling TotalRevenue for most companies in 2026, so OperatingRevenue is asked for as well.
_FIELDS = {"TotalRevenue": "revenue", "OperatingRevenue": "operating_revenue", "NetIncome": "net_income", "FreeCashFlow": "free_cash_flow", "DilutedEPS": "diluted_eps"}


def company_fundamentals(http: httpx.Client, ticker: str) -> list[dict]:
    types = ",".join(f"{p}{f}" for p in ("quarterly", "annual") for f in _FIELDS)
    now = int(datetime.now(UTC).timestamp())
    r = http.get(f"{YAHOO}/ws/fundamentals-timeseries/v1/finance/timeseries/{yahoo_symbol(ticker)}",
                 params={"type": types, "period1": now - 6 * 365 * 86400, "period2": now})
    if r.status_code == 404:
        return []
    r.raise_for_status()
    rows: dict[tuple, dict] = {}
    for series in r.json()["timeseries"]["result"] or []:
        kind = series["meta"]["type"][0]
        period, field = ("Q", kind[9:]) if kind.startswith("quarterly") else ("A", kind[6:])
        for pt in series.get(kind) or []:
            if pt and pt.get("reportedValue"):
                key = (period, pt["asOfDate"])
                row = rows.setdefault(key, {"ticker": ticker, "period": period, "period_end": date.fromisoformat(pt["asOfDate"]),
                                            **dict.fromkeys(_FIELDS.values())})
                row[_FIELDS[field]] = pt["reportedValue"]["raw"]
    # One definition per company and period type: growth must never compare one measure with the other.
    for period in ("Q", "A"):
        group = [r for (p, _), r in rows.items() if p == period]
        use_operating = sum(r["operating_revenue"] is not None for r in group) >= sum(r["revenue"] is not None for r in group)
        for r in group:
            operating = r.pop("operating_revenue")
            if use_operating:
                r["revenue"] = operating
    return list(rows.values())


# --- Macro (FRED's public CSV downloads; no key) ----------------------------

def fred_series(http: httpx.Client, series: str, start: str) -> list[dict]:
    r = http.get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series, "cosd": start})
    r.raise_for_status()
    out = []
    for row in csv.DictReader(io.StringIO(r.text)):
        if row[series] not in ("", "."):
            out.append({"series": series, "day": date.fromisoformat(row["observation_date"]), "value": float(row[series])})
    return out


# --- U.S. Senate (opt-in: the site requires each user to accept its terms) --

SENATE = "https://efdsearch.senate.gov"


def senate_index(http: httpx.Client, since: date) -> list[dict]:
    """List electronic Senate PTRs. Only call after the user has accepted the site's terms."""
    if not config.SENATE_TERMS_ACCEPTED:
        raise PermissionError("Set CAPITOL_SENATE_TERMS_ACCEPTED=1 after reading the Senate eFD terms of use")
    page = http.get(f"{SENATE}/search/home/")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page.text)[1]
    http.post(f"{SENATE}/search/home/", data={"csrfmiddlewaretoken": token, "prohibition_agreement": "1"},
              headers={"Referer": f"{SENATE}/search/home/"}).raise_for_status()
    out, start = [], 0
    while True:
        r = http.post(f"{SENATE}/search/report/data/", headers={"Referer": f"{SENATE}/search/", "X-CSRFToken": http.cookies.get("csrftoken", "")},
                      data={"start": start, "length": 100, "report_types": "[11]", "filer_types": "[]",
                            "submitted_start_date": since.strftime("%m/%d/%Y 00:00:00"), "submitted_end_date": "",
                            "candidate_state": "", "senator_state": "", "office_id": "", "first_name": "", "last_name": ""})
        r.raise_for_status()
        rows = r.json()["data"]
        out += [x for x in map(senate_index_row, rows) if x]
        start += 100
        if len(rows) < 100:
            return out


def senate_index_row(row: list[str]) -> dict | None:
    m = re.search(r'href="(/search/view/(ptr|paper)/([0-9a-fA-F-]+)/)"', row[3])
    if not m:
        return None
    return {"first": row[0].strip(), "last": row[1].strip(), "doc_id": m[3], "paper": m[2] == "paper", "url": SENATE + m[1],
            "filing_date": datetime.strptime(row[4].strip(), "%m/%d/%Y").date()}


def lookback(days: int) -> date:
    return date.today() - timedelta(days=days)


def dumps(x) -> str:
    return json.dumps(x, separators=(",", ":"), default=str)
