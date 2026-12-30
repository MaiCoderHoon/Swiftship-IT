"""Database connection. Reads DATABASE_URL from the environment or a .env file."""
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy env.example to .env and fill it in.")
    return psycopg.connect(url, connect_timeout=10)  # fail instead of hanging if the database is down


if __name__ == "__main__":
    # Quick check: python -m api.db
    with get_connection() as conn:
        print(conn.execute("select version()").fetchone()[0])
