from datetime import date
from pathlib import Path

import fakeredis
import pytest
from fastapi.testclient import TestClient

from capitol import api, config, db, demo, pipeline

PDF = Path(__file__).parent / "fixtures" / "20034815.pdf"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    eng = db.engine(f"sqlite:///{(tmp_path_factory.mktemp('db') / 't.db').as_posix()}")
    demo.seed(eng, date(2026, 6, 30))
    api.app.dependency_overrides[api.get_engine] = lambda: eng
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_every_page_the_site_links_to_exists(client):
    meta = client.get("/api/meta").json()
    assert meta["demo"] is True and meta["closed"] > 0
    for p in client.get("/api/politicians").json():
        assert p["name"].endswith("Example")
        assert client.get(f"/api/politicians/{p['id']}").status_code == 200
    for c in client.get("/api/companies").json():
        d = client.get(f"/api/companies/{c['ticker']}").json()
        assert client.get(f"/api/prices/{c['ticker']}").json()["day"]
        for x in d["transactions"]:
            assert client.get(f"/api/filings/{x['doc']}").status_code == 200
    assert client.get("/api/politicians/nobody").status_code == 404


def test_forecast_numbers_are_probabilities(client):
    dash = client.get("/api/dashboard").json()
    assert dash["conviction"] and 0 <= dash["macro_score"] <= 100
    for c in dash["conviction"]:
        assert 0 <= c["score"] <= 100 and [h["days"] for h in c["horizons"]] == [30, 90, 180]
        for h in c["horizons"]:
            if h["p_beat"] is not None:
                assert 0 <= h["p_low"] <= h["p_beat"] <= h["p_high"] <= 1


def test_upload_extracts_then_saves_once(client):
    send = lambda **d: client.post("/api/upload", files={"file": ("x.pdf", PDF.read_bytes(), "application/pdf")}, data=d)
    r = send().json()
    assert r["saved"] is False and len(r["transactions"]) == 3
    assert send(save="true").json()["saved"] is True
    assert send(save="true").status_code == 409


def test_upload_rejects_other_files(client):
    assert client.post("/api/upload", files={"file": ("x.pdf", b"hello")}).status_code == 415
    assert client.post("/api/upload", files={"file": ("x.pdf", b"%PDF-1.4 broken")}).status_code == 422


def test_cache_is_used_and_survives_an_outage(client, monkeypatch):
    server = fakeredis.FakeServer()
    fake = fakeredis.FakeRedis(server=server, decode_responses=True)
    monkeypatch.setattr(api, "get_cache", lambda: fake)
    first = client.get("/api/macro").text
    assert fake.get("macro") == first == client.get("/api/macro").text
    server.connected = False
    assert client.get("/api/macro").text == first


def test_demo_and_real_data_never_mix(tmp_path):
    eng = db.engine(f"sqlite:///{(tmp_path / 'x.db').as_posix()}")
    assert pipeline.is_demo(eng) is None
    with eng.begin() as conn:
        pipeline.save_filer(conn, {"id": "a", "name": "A", "chamber": "House", "party": None, "state_district": None, "committees": "[]"})
        pipeline.save_filing(conn, "1", "a", "House", date(2026, 1, 1), "", "parsed", "demo", None)
    assert pipeline.is_demo(eng) is True
    with eng.begin() as conn:
        pipeline.save_filing(conn, "2", "a", "House", date(2026, 1, 1), "", "parsed", "text", None)
    assert pipeline.is_demo(eng) is False


def test_schema_file_is_current():
    assert (config.ROOT / "schema.sql").read_text(encoding="utf-8") == db.postgres_ddl()
