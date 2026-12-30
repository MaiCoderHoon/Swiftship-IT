"""The live web app. It only reads. All dollar figures are summed in SQL / Python
(see api/dashboard.py and api/report.py) and arrive here as ready-made text.

Run locally:
    uvicorn app:app                 (the API)
    cd web && npm run dev           (the dashboard, which proxies /api to the API)
Build for production:  cd web && npm run build   ->   web/dist, served at "/".
"""
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from api.dashboard import TYPE_LABELS, dashboard, exception_detail, quarantine_list
from api.db import get_connection

ROOT = Path(__file__).resolve().parent
log = logging.getLogger(__name__)
app = FastAPI()


def _read():
    """Open a connection, or turn any failure into a 503 that leaks no detail."""
    try:
        return get_connection()
    except Exception:
        log.exception("database connection failed")
        raise HTTPException(503, "The report could not be read from the database.")


@app.get("/api/dashboard")
def api_dashboard(carrier: str | None = None, tier: str | None = None,
                  type: str | None = None):
    """KPIs, money cards, flow and the work queue for the given filters."""
    if type is not None and type not in TYPE_LABELS:
        raise HTTPException(422, f"unknown exception type {type!r}")
    try:
        with _read() as conn:
            data = dashboard(conn, carrier=carrier, tier=tier, exception_type=type)
    except HTTPException:
        raise
    except Exception:
        log.exception("dashboard failed")
        raise HTTPException(503, "The report could not be read from the database.")
    if data is None:  # no exception rows yet: say so, rather than show $0.00 as a result
        raise HTTPException(503, "The report is not built yet. Run: python -m api.report")
    return data


@app.get("/api/exceptions/{exception_id}")
def api_exception(exception_id: int):
    """One exception: the ERP, tracking and invoice records side by side."""
    try:
        with _read() as conn:
            data = exception_detail(conn, exception_id)
    except HTTPException:
        raise
    except Exception:
        log.exception("exception detail failed")
        raise HTTPException(503, "The record could not be read from the database.")
    if data is None:
        raise HTTPException(404, "No such exception. The report may have been rebuilt; reload.")
    return data


@app.get("/api/quarantine")
def api_quarantine():
    """The quarantined records with their exact reason."""
    try:
        with _read() as conn:
            return {"records": quarantine_list(conn)}
    except HTTPException:
        raise
    except Exception:
        log.exception("quarantine failed")
        raise HTTPException(503, "The quarantine list could not be read from the database.")


@app.get("/docs/root-causes.md")
def root_causes():
    return FileResponse(ROOT / "docs" / "root-causes.md", media_type="text/plain")


# The built dashboard. Every /api route above takes priority over these files.
# check_dir is off so the app still imports before `npm run build` has run.
app.frontend("/", directory=str(ROOT / "web" / "dist"), check_dir=False)
