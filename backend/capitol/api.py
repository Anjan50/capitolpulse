"""Read API over the computed pages, plus PDF upload. Meant for local or private use."""
import json
import os
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.engine import Engine

from . import compute, config, db
from .parser import NoTextLayer, parse_ptr
from .pipeline import filer_row, save_filer, save_filing

MAX_UPLOAD = 15 * 1024 * 1024
CACHE_SECONDS = 600


@lru_cache
def get_engine() -> Engine:
    return db.engine()


@lru_cache
def get_cache():
    if not config.REDIS_URL:
        return None
    import redis
    return redis.Redis.from_url(config.REDIS_URL, decode_responses=True, socket_timeout=1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("CAPITOL_DEMO_IF_EMPTY") == "1":
        with get_engine().connect() as conn:
            empty = conn.execute(select(db.views.c.path).limit(1)).first() is None
        if empty:
            from .demo import seed
            seed(get_engine())
    yield


app = FastAPI(title="CapitolPulse", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CAPITOL_ORIGINS", "http://localhost:3000").split(","), allow_methods=["GET", "POST"], allow_headers=["*"])
Eng = Annotated[Engine, Depends(get_engine)]


def cached(key: str, build) -> str | None:
    """Redis when configured. A cache outage falls through to the database."""
    import redis
    cache = get_cache()
    if cache:
        try:
            if hit := cache.get(key):
                return hit
        except redis.RedisError:
            cache = None
    body = build()
    if cache and body is not None:
        try:
            cache.set(key, body, ex=CACHE_SECONDS)
        except redis.RedisError:
            pass
    return body


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/upload")
def upload(eng: Eng, file: UploadFile, save: Annotated[bool, Form()] = False):
    """Extract a PTR PDF. With save=true it is stored and used after the next `compute`."""
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "The PDF is larger than 15 MB")
    if not data.startswith(b"%PDF"):
        raise HTTPException(415, "That file is not a PDF")
    parser = "text"
    try:
        parsed = parse_ptr(data)
    except NoTextLayer:
        if not config.ENABLE_VISION:
            raise HTTPException(422, "This is a scanned filing. Set CAPITOL_ENABLE_VISION=1 on the server to read scans with Claude.") from None
        from .vision import VisionFailed, parse_scan
        try:
            parsed, parser = parse_scan(data), "vision"
        except VisionFailed as e:
            raise HTTPException(502, str(e)) from e
    except Exception as e:
        raise HTTPException(422, "The PDF could not be read as a Periodic Transaction Report") from e
    if not parsed.transactions and not parsed.unread_rows:
        raise HTTPException(422, "No transactions found. Is this a House Periodic Transaction Report?")
    saved = False
    if save:
        if not parsed.doc_id or not parsed.filer_name:
            raise HTTPException(422, "The filing number or filer name could not be read, so it was not saved")
        with eng.begin() as conn:
            if conn.execute(select(db.filings.c.doc_id).where(db.filings.c.doc_id == parsed.doc_id)).first():
                raise HTTPException(409, f"Filing {parsed.doc_id} is already stored")
            seat = parsed.state_district
            known = conn.scalars(select(db.filers).where(db.filers.c.state_district == seat)).all() if seat else []
            last = parsed.filer_name.split()[-1]
            row = filer_row(None, {"first": " ".join(parsed.filer_name.removeprefix("Hon. ").split()[:-1]), "last": last, "state_district": seat}, "House")
            match = next((f for f in known if conn.scalar(select(db.filers.c.name).where(db.filers.c.id == f)).split()[-1] == last), None)
            if not match:
                save_filer(conn, row)
            filed = parsed.signed_date or date.today()
            save_filing(conn, parsed.doc_id, match or row["id"], "House", filed, "", "parsed", parser, parsed)
        saved = True
    return {"parser": parser, "saved": saved, **parsed.model_dump(mode="json")}


@app.get("/api/prices/{ticker}")
def price_history(eng: Eng, ticker: str):
    def build():
        with eng.connect() as conn:
            p = compute.price_payload(conn, ticker)
        return json.dumps(p, default=str) if p["day"] else None
    return _send(cached(f"prices/{ticker}", build))


@app.get("/api/{path:path}")
def page(eng: Eng, path: str):
    def build():
        with eng.connect() as conn:
            return conn.scalar(select(db.views.c.body).where(db.views.c.path == path))
    return _send(cached(path, build))


def _send(body: str | None) -> Response:
    if body is None:
        raise HTTPException(404, "Not found")
    return Response(body, media_type="application/json", headers={"Cache-Control": "max-age=300"})
