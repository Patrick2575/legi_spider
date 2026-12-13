from typing import Any

import psycopg

from legi_index import db

Conn = psycopg.Connection[dict[str, Any]]


def test_migrate_creates_tables(conn: Conn) -> None:
    rows = conn.execute(
        "select table_name from information_schema.tables where table_schema='public'"
    ).fetchall()
    assert {"texte", "article_version", "lien", "sync_etat", "schema_migrations"} <= {
        r["table_name"] for r in rows
    }


def test_migrate_is_idempotent(conn: Conn) -> None:
    assert db.migrate(conn) == []


def test_seed_textes(conn: Conn) -> None:
    rows = conn.execute("select alias from texte order by alias").fetchall()
    assert [r["alias"] for r in rows] == ["CGI", "CGIAN1", "CGIAN2", "CGIAN3", "CGIAN4", "LPF"]
    assert conn.execute("select id from texte where alias='LPF'").fetchone() == {"id": "LEGITEXT000006069583"}
