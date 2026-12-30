"""The live web app. It only reads: `python -m api.report` builds the numbers it shows.

Run locally: uvicorn app:app
"""
import logging
from datetime import timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from api.db import get_connection
from api.report import NO_DISPUTE_DATA_CENTS, build_report, usd

ROOT = Path(__file__).resolve().parent
log = logging.getLogger(__name__)
app = FastAPI()


@app.get("/api/summary")
def summary():
    """Money arrives in the page as ready-made text, so the page never does arithmetic."""
    try:
        with get_connection() as conn:
            exposed_cents, at_risk_cents = build_report(conn)[3]
            as_of = conn.execute("SELECT max(as_of) FROM exceptions").fetchone()[0]
    except Exception:
        log.exception("summary failed")  # the detail goes to the server log, never to the page
        raise HTTPException(503, "The report could not be read from the database.")
    if as_of is None:  # no rows: say so, rather than show $0.00 as if it were a result
        raise HTTPException(503, "The report is not built yet. Run: python -m api.report")
    return {
        "project": "SwiftShip reconciliation",
        "as_of": f"{as_of.astimezone(timezone.utc):%d %b %Y %H:%M} UTC",
        "at_risk": usd(at_risk_cents),
        "disputed": usd(NO_DISPUTE_DATA_CENTS),
        "credited": usd(NO_DISPUTE_DATA_CENTS),
    }


@app.get("/docs/root-causes.md")
def root_causes():
    return FileResponse(ROOT / "docs" / "root-causes.md", media_type="text/plain")


@app.get("/")
def page():
    return FileResponse(ROOT / "public" / "index.html")
