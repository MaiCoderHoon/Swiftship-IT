"""Database connection. Reads DATABASE_URL from the environment or a .env file."""
import os
from urllib.parse import urlsplit, urlunsplit

import psycopg
from dotenv import load_dotenv

load_dotenv()


def _url():
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy env.example to .env and fill it in.")
    return url


def get_connection():
    return psycopg.connect(_url(), connect_timeout=10)  # fail instead of hanging if the database is down


def direct_url(url):
    """Neon's pooled host has '-pooler' in its first label; without it, the connection is direct."""
    parts = urlsplit(url)
    userinfo, at, host = parts.netloc.rpartition("@")
    return urlunsplit(parts._replace(netloc=userinfo + at + host.replace("-pooler.", ".", 1)))


def get_direct_connection():
    """For work that needs a session of its own (temporary tables, SET), which Neon's pooled
    connection does not support. Autocommit, so each block says where its transaction is."""
    return psycopg.connect(direct_url(_url()), connect_timeout=10, autocommit=True)


if __name__ == "__main__":
    # Quick check: python -m api.db
    with get_connection() as conn:
        print(conn.execute("select version()").fetchone()[0])
