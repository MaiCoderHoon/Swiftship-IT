"""Tests for the live web app. The database ones use a throwaway schema, like test_loader_db."""
import os
import uuid
from pathlib import Path

import pytest
from fastapi import HTTPException

import app as web
from api.db import get_direct_connection
from api.ingest import load_file
from api.load import FILES
from api.reconcile import read_as_of, reconcile
from api.report import build_report, usd

ROOT = Path(__file__).resolve().parent.parent
needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not Path(".env").exists(),
                              reason="DATABASE_URL is not set")


@pytest.fixture()
def schema(monkeypatch):
    """An empty copy of the tables. The app is pointed at it for the length of one test."""
    name = "t_" + uuid.uuid4().hex[:10]
    admin = get_direct_connection()
    admin.execute(f"CREATE SCHEMA {name}")
    admin.execute(f"SET search_path TO {name}")
    admin.execute((ROOT / "api" / "schema.sql").read_text())

    def connect():
        c = get_direct_connection()
        c.execute(f"SET search_path TO {name}")
        return c

    monkeypatch.setattr(web, "get_connection", connect)
    yield admin
    admin.execute(f"DROP SCHEMA {name} CASCADE")
    admin.close()


@needs_db
def test_empty_report_is_an_error_not_zero_dollars(schema):
    with pytest.raises(HTTPException) as error:
        web.api_dashboard()
    assert error.value.status_code == 503
    assert "not built" in error.value.detail


@needs_db
def test_dashboard_matches_the_report(schema):
    for source, name in FILES:
        load_file(schema, source, ROOT / "data" / name)
    reconcile(schema)
    at_risk_cents = build_report(schema)[3][1]
    got = web.api_dashboard()
    assert at_risk_cents > 0
    assert got["money"]["at_risk"] == usd(at_risk_cents)
    assert got["kpis"]["at_risk"] == usd(at_risk_cents)
    assert got["as_of"] == f"{read_as_of():%d %b %Y %H:%M} UTC"
    assert got["money"]["disputed"] == got["money"]["credited"] == "$0.00"


@needs_db
def test_detail_and_quarantine_endpoints(schema):
    for source, name in FILES:
        load_file(schema, source, ROOT / "data" / name)
    reconcile(schema)
    first = web.api_dashboard()["queue"][0]
    detail = web.api_exception(first["id"])
    assert detail["order_id"] == first["order_id"]
    assert {"erp", "tracking", "invoice"} <= set(detail)
    assert web.api_quarantine()["records"]


@needs_db
def test_unknown_exception_type_is_rejected(schema):
    with pytest.raises(HTTPException) as error:
        web.api_dashboard(type="not_a_real_type")
    assert error.value.status_code == 422


@needs_db
def test_missing_exception_is_not_found(schema):
    for source, name in FILES:
        load_file(schema, source, ROOT / "data" / name)
    reconcile(schema)
    with pytest.raises(HTTPException) as error:
        web.api_exception(10 ** 9)
    assert error.value.status_code == 404


@needs_db
def test_root_causes_match_the_markdown(schema):
    for source, name in FILES:
        load_file(schema, source, ROOT / "data" / name)
    reconcile(schema)
    got = web.api_root_causes()
    text = (ROOT / "docs" / "root-causes.md").read_text(encoding="utf-8")
    assert len(got["causes"]) == 3
    for c in got["causes"]:
        assert f"## {c['order_id']}: " in text and f"penalty {c['penalty']}" in text
        assert c["story"] in text
        assert all(0 <= m["pos"] <= 100 for m in c["timeline"]["marks"])


@needs_db
def test_root_causes_before_the_report_is_an_error(schema):
    with pytest.raises(HTTPException) as error:
        web.api_root_causes()
    assert error.value.status_code == 503


def test_database_error_hides_the_detail(monkeypatch):
    def broken():
        raise RuntimeError("postgresql://user:secret@host/db refused")

    monkeypatch.setattr(web, "get_connection", broken)
    with pytest.raises(HTTPException) as error:
        web.api_dashboard()
    assert error.value.status_code == 503
    assert "secret" not in error.value.detail and "host" not in error.value.detail


def test_the_app_serves_the_built_dashboard_and_root_causes():
    # The API routes exist and the built frontend is mounted at "/".
    paths = {r.path for r in web.app.routes if hasattr(r, "path")}
    assert {"/api/dashboard", "/api/exceptions/{exception_id}", "/api/quarantine", "/api/root-causes"} <= paths
    assert Path(web.root_causes().path) == ROOT / "docs" / "root-causes.md"
