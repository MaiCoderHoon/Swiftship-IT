"""Create the tables. Safe to run twice: python -m api.init_db"""
from pathlib import Path

from api.db import get_connection

SCHEMAS = [Path(__file__).with_name(name) for name in ("schema.sql", "demo_schema.sql")]


def init_db():
    with get_connection() as conn:
        for schema in SCHEMAS:
            conn.execute(schema.read_text(encoding="utf-8"))
    print("Schema applied.")


if __name__ == "__main__":
    init_db()
