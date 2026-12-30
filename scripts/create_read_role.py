"""Create the read-only login the live app uses. Run: python -m scripts.create_read_role

Connects with the owner DATABASE_URL. Creates swiftship_read, lets it SELECT from the one
table the live app reads, and writes its connection string to .env.vercel, which git ignores.
The password is never printed.

Safe to run again: while .env.vercel exists only the grants are applied, because a new password
would lock out the live app. To change the password, delete .env.vercel, run this, then set
Vercel's DATABASE_URL from the new file and redeploy.
"""
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from psycopg import sql

from api.db import get_connection

ROLE = "swiftship_read"
# Everything the live app reads. The dashboard added the three source tables and quarantine
# for the side-by-side record view and the Quarantine tab. A new table needs its own grant.
TABLES = ["exceptions", "orders", "tracking_events", "invoices", "quarantine"]
ENV_FILE = Path(__file__).resolve().parent.parent / ".env.vercel"


def read_url(owner_url, password):
    """The owner's connection string with the user and password swapped."""
    parts = urlsplit(owner_url)
    host = parts.netloc.rsplit("@", 1)[1]
    return urlunsplit(parts._replace(netloc=f"{ROLE}:{password}@{host}"))


def main():
    password = secrets.token_urlsafe(32)  # letters, digits, - and _, so it is safe inside a URL
    role = sql.Identifier(ROLE)
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,)).fetchone()
        new_password = not (exists and ENV_FILE.exists())  # the live app holds the saved one
        if new_password:
            verb = sql.SQL("ALTER" if exists else "CREATE")
            conn.execute(sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(verb, role, sql.Literal(password)))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        for table in TABLES:
            conn.execute(sql.SQL("GRANT SELECT ON public.{} TO {}").format(sql.Identifier(table), role))
    print(f"{ROLE} can SELECT from: {', '.join(TABLES)}")
    if new_password:
        ENV_FILE.write_text(f"DATABASE_URL={read_url(os.environ['DATABASE_URL'], password)}\n", encoding="utf-8")
        print(f"New password saved in {ENV_FILE.name}. Set Vercel's DATABASE_URL from it, then redeploy.")
    else:
        print(f"Password unchanged ({ENV_FILE.name} kept).")


if __name__ == "__main__":
    main()
