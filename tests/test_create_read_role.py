"""The role script, checked against a fake database so no real login is touched."""
from scripts import create_read_role as script


class FakeConnection:
    def __init__(self, role_exists):
        self.role_exists, self.statements = role_exists, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, query, params=None):
        self.statements.append(repr(query))
        row = (1,) if self.role_exists else None
        return type("Result", (), {"fetchone": lambda _: row})()


def run(monkeypatch, tmp_path, role_exists):
    conn = FakeConnection(role_exists)
    monkeypatch.setattr(script, "get_connection", lambda: conn)
    monkeypatch.setattr(script, "ENV_FILE", tmp_path / ".env.vercel")
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner:pw@host/db?sslmode=require")
    script.main()
    return conn.statements


def test_first_run_sets_a_password_and_saves_it(monkeypatch, tmp_path):
    statements = run(monkeypatch, tmp_path, role_exists=False)
    assert any("PASSWORD" in s for s in statements)
    saved = (tmp_path / ".env.vercel").read_text()
    assert saved.startswith("DATABASE_URL=postgresql://swiftship_read:")
    assert saved.strip().endswith("@host/db?sslmode=require") and "pw@" not in saved


def test_second_run_keeps_the_password_the_live_app_uses(monkeypatch, tmp_path):
    (tmp_path / ".env.vercel").write_text("DATABASE_URL=unchanged\n")
    statements = run(monkeypatch, tmp_path, role_exists=True)
    assert not any("PASSWORD" in s for s in statements)
    assert any("GRANT SELECT" in s for s in statements)  # new tables still get their grant
    assert (tmp_path / ".env.vercel").read_text() == "DATABASE_URL=unchanged\n"


def test_the_public_login_can_write_demo_tables_only(monkeypatch, tmp_path):
    statements = run(monkeypatch, tmp_path, role_exists=True)
    grants = [s for s in statements if "GRANT" in s]
    writes = [s for s in grants if any(word in s for word in ("INSERT", "UPDATE", "DELETE", "TRUNCATE", "ALL"))]
    assert len(writes) == len(script.DEMO_TABLES)
    assert all("demo_" in s and "UPDATE" not in s and "TRUNCATE" not in s for s in writes)
    assert not any(f"Identifier('{table}')" in s for s in writes for table in script.TABLES + ["load_batches"])
