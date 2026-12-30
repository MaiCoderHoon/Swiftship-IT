"""Create the tables. Safe to run twice: python -m api.init_db"""
from pathlib import Path

from api.db import get_connection

SCHEMA = Path(__file__).with_name("schema.sql")


def init_db():
    with get_connection() as conn:
        conn.execute(SCHEMA.read_text())
    print("Schema applied.")


if __name__ == "__main__":
    init_db()
