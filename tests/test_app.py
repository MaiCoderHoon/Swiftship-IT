"""Tests for the live web app. The database ones use a throwaway schema, like test_loader_db."""
import os
import re
import uuid
from pathlib import Path

import pytest
from fastapi import HTTPException

import app as web
from api.db import get_connection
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
    admin = get_connection()
    admin.autocommit = True
    admin.execute(f"CREATE SCHEMA {name}")
    admin.execute(f"SET search_path TO {name}")
    admin.execute((ROOT / "api" / "schema.sql").read_text())

    def connect():
        c = get_connection()
        c.execute(f"SET search_path TO {name}")
        return c

    monkeypatch.setattr(web, "get_connection", connect)
    yield admin
    admin.execute(f"DROP SCHEMA {name} CASCADE")
    admin.close()


@needs_db
def test_empty_report_is_an_error_not_zero_dollars(schema):
    with pytest.raises(HTTPException) as error:
        web.summary()
    assert error.value.status_code == 503
    assert "not built" in error.value.detail


@needs_db
def test_summary_matches_the_report(schema):
    for source, name in FILES:
        load_file(schema, source, ROOT / "data" / name)
    reconcile(schema)
    at_risk_cents = build_report(schema)[3][1]
    got = web.summary()
    assert at_risk_cents > 0
    assert got["at_risk"] == usd(at_risk_cents)
    assert got["as_of"] == f"{read_as_of():%d %b %Y %H:%M} UTC"
    assert got["disputed"] == got["credited"] == "$0.00"


def test_database_error_hides_the_detail(monkeypatch):
    def broken():
        raise RuntimeError("postgresql://user:secret@host/db refused")

    monkeypatch.setattr(web, "get_connection", broken)
    with pytest.raises(HTTPException) as error:
        web.summary()
    assert error.value.status_code == 503
    assert "secret" not in error.value.detail and "host" not in error.value.detail


def test_page_types_in_no_money_and_links_the_root_causes():
    html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"\$\s?\d", html)
    assert 'href="docs/root-causes.md"' in html
    assert Path(web.root_causes().path) == ROOT / "docs" / "root-causes.md"
    assert Path(web.page().path) == ROOT / "public" / "index.html"
