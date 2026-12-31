"""The live web app. The real tables are only read; the demo buttons write demo_ tables only
(see api/demo.py). All dollar figures are summed in SQL / Python (see api/dashboard.py and
api/report.py) and arrive here as ready-made text.

Run locally:
    uvicorn app:app                 (the API)
    cd web && npm run dev           (the dashboard, which proxies /api to the API)
Build for production:  cd web && npm run build   ->   web/dist, served at "/".
"""
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from api import demo as demo_data
from api.dashboard import TYPE_LABELS, dashboard, exception_detail
from api.db import get_connection, get_direct_connection
from api.diagnosis import diagnose
from api.documents import root_causes_view

ROOT = Path(__file__).resolve().parent
log = logging.getLogger(__name__)
app = FastAPI()


@contextmanager
def _db(failure, demo=False):
    """A connection for one request. Any unexpected failure becomes a 503 that leaks no detail.
    The demo needs a direct connection; everything else uses the normal one."""
    try:
        with (get_direct_connection() if demo else get_connection()) as conn:
            yield conn
    except HTTPException:
        raise
    except demo_data.DemoError as e:
        raise HTTPException(e.status, e.message)
    except (psycopg.DataError, ArithmeticError) as e:  # a typed value the database cannot hold
        log.warning("demo input refused: %s", e)
        raise HTTPException(422, "The database cannot store that value. Nothing was saved.")
    except Exception:
        log.exception("request failed")
        raise HTTPException(503, failure)


@app.get("/api/dashboard")
def api_dashboard(carrier: str | None = None, tier: str | None = None,
                  type: str | None = None, demo: bool = False):
    """KPIs, money cards, flow and the work queue for the given filters."""
    if type is not None and type not in TYPE_LABELS:
        raise HTTPException(422, f"unknown exception type {type!r}")
    read = demo_data.dashboard_view if demo else dashboard
    with _db("The report could not be read from the database.", demo) as conn:
        data = read(conn, carrier=carrier, tier=tier, exception_type=type)
    if data is None:  # no exception rows yet: say so, rather than show $0.00 as a result
        raise HTTPException(503, "The report is not built yet. Run: python -m api.report")
    return data


@app.get("/api/exceptions/{exception_id}")
def api_exception(exception_id: int, demo: bool = False):
    """One exception: the ERP, tracking and invoice records side by side."""
    read = demo_data.exception_view if demo else exception_detail
    with _db("The record could not be read from the database.", demo) as conn:
        data = read(conn, exception_id)
    if data is None:
        raise HTTPException(404, "No such exception. The report may have been rebuilt; reload.")
    return data


@app.get("/api/exceptions/{exception_id}/diagnosis")
def api_diagnosis(exception_id: int, demo: bool = False):
    """A short diagnosis of one exception, from Gemini or the template (see api/diagnosis.py)."""
    detail = api_exception(exception_id, demo)  # the database connection is closed again by now
    return diagnose(detail)


@app.get("/api/quarantine")
def api_quarantine(demo: bool = False):
    """The quarantined records with their exact reason."""
    with _db("The quarantine list could not be read from the database.", demo) as conn:
        if demo:
            with demo_data.scratch(conn):
                return {"records": demo_data.quarantine_view(conn)}
        return {"records": demo_data.quarantine_view(conn)}


# ---------- the demo buttons. Every write lands in a demo_ table. ----------

class Fix(BaseModel):
    source: str
    record_hash: str
    fields: dict[str, str]


class Action(BaseModel):
    exception_id: int
    action: Literal["approve", "resolve", "escalate"]
    demo: bool = False


NOT_SAVED = "The demo could not save that. Nothing was changed."


@app.post("/api/demo/feed")
def api_demo_feed():
    with _db(NOT_SAVED, demo=True) as conn:
        return demo_data.add_feed(conn)


@app.post("/api/demo/fix")
def api_demo_fix(fix: Fix):
    with _db(NOT_SAVED, demo=True) as conn:
        return demo_data.add_fix(conn, fix.source, fix.record_hash, fix.fields)


@app.post("/api/demo/actions")
def api_demo_action(press: Action):
    with _db(NOT_SAVED, demo=True) as conn:
        return demo_data.add_action(conn, press.exception_id, press.action, press.demo)


@app.get("/api/demo/actions")
def api_demo_action_log():
    with _db("The action log could not be read from the database.") as conn:
        return {"actions": demo_data.action_log(conn)}


@app.post("/api/demo/reset")
def api_demo_reset():
    with _db(NOT_SAVED, demo=True) as conn:
        demo_data.reset(conn)
    return {"reset": True}


@app.get("/api/root-causes")
def api_root_causes():
    """The top 3 exceptions by money, with what happened. Always the real data."""
    with _db("The root causes could not be read from the database.") as conn:
        data = root_causes_view(conn)
    if data is None:
        raise HTTPException(503, "The report is not built yet. Run: python -m api.report")
    return data


@app.get("/docs/root-causes.md")
def root_causes():
    return FileResponse(ROOT / "docs" / "root-causes.md", media_type="text/plain")


# The built dashboard. Every /api route above takes priority over these files.
# check_dir is off so the app still imports before `npm run build` has run.
app.frontend("/", directory=str(ROOT / "web" / "dist"), check_dir=False)
