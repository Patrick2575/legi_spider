"""Connexion à PostgreSQL, migrations du schéma, catalogue des textes."""

from importlib import resources
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.sql import SQL

from legi_index import config
from legi_spider.textes import TEXTES

Connexion = psycopg.Connection[dict[str, Any]]


def connect(url: str | None = None) -> Connexion:
    """Connexion dont les lignes sont des dictionnaires."""
    return psycopg.connect(url or config.database_url(), row_factory=dict_row)


def migrate(conn: Connexion) -> list[str]:
    """Applique dans l'ordre les migrations absentes de schema_migrations ; renvoie leurs noms."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
    )
    deja = {r["version"] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
    fichiers = sorted(
        (f for f in resources.files("legi_index.migrations").iterdir() if f.name.endswith(".sql")),
        key=lambda f: f.name,
    )
    appliquees: list[str] = []
    for f in fichiers:
        if f.name in deja:
            continue
        conn.execute(SQL(f.read_text(encoding="utf-8")))
        conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (f.name,))
        appliquees.append(f.name)
    conn.commit()
    return appliquees


def seed_textes(conn: Connexion) -> None:
    """Insère ou met à jour les textes du catalogue de legi-spider."""
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO texte (id, alias, titre) VALUES (%s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET alias = EXCLUDED.alias, titre = EXCLUDED.titre",
            [(texte_id, alias, titre) for alias, (texte_id, titre) in TEXTES.items()],
        )
    conn.commit()
