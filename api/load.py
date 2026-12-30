"""Load every seed file: python -m api.load [data_dir]   (safe to run twice)"""
import sys
from pathlib import Path

from api.db import get_connection
from api.ingest import load_file

FILES = [("erp", "erp_orders.csv"), ("erp", "erp_orders.json"), ("tracking", "tracking_events.json"),
         ("invoice", "invoices.json"), ("invoice", "invoices.csv")]


def main(data_dir="data"):
    with get_connection() as conn:
        conn.autocommit = True  # each file is its own transaction (see load_file)
        for source, name in FILES:
            r = load_file(conn, source, Path(data_dir) / name)
            print(f"{r['file']:22} read {r['rows_read']:4}  inserted {r['inserted']:4}  "
                  f"duplicate {r['duplicate']:3}  quarantined {r['quarantined']:3}")


if __name__ == "__main__":
    main(*sys.argv[1:])
