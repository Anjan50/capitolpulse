"""Settings, all from environment variables so nothing secret lives in the repo."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.getenv("CAPITOL_DATA_DIR", ROOT / "data"))
CACHE = DATA / "cache"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(DATA / 'capitol.db').as_posix()}")
REDIS_URL = os.getenv("REDIS_URL", "")
EXPORT_DIR = Path(os.getenv("CAPITOL_EXPORT_DIR", ROOT / "web" / "public" / "data"))

FIRST_YEAR = int(os.getenv("CAPITOL_FIRST_YEAR", "2023"))
PRICE_START = f"{FIRST_YEAR - 1}-01-01"  # a year of run-up for the 200-day average

# Sent to every data source. Set your own contact string if a source asks for one.
USER_AGENT = os.getenv("CAPITOL_USER_AGENT", "Mozilla/5.0 (compatible; filings-client/0.1)")

# Reading scanned filings calls the Claude API and costs money, so it is opt-in.
ENABLE_VISION = os.getenv("CAPITOL_ENABLE_VISION") == "1"
VISION_MODEL = os.getenv("CAPITOL_VISION_MODEL", "claude-opus-5-6")

# The Senate site makes each visitor agree to its terms of use. Read them at
# https://efdsearch.senate.gov/search/home/ and set this to 1 only if you agree.
SENATE_TERMS_ACCEPTED = os.getenv("CAPITOL_SENATE_TERMS_ACCEPTED") == "1"
