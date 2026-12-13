from collections.abc import Iterator
from typing import Any

import psycopg
import pytest
from typer.testing import CliRunner

from legi_index import config, db


@pytest.fixture(scope="session")
def _base_de_test() -> Iterator[str]:
    url = config.test_database_url()
    try:
        with db.connect(url) as c:
            c.execute("DROP SCHEMA public CASCADE")
            c.execute("CREATE SCHEMA public")
            db.migrate(c)
            db.seed_textes(c)
            c.commit()
    except psycopg.OperationalError as e:
        pytest.fail(
            f"PostgreSQL injoignable : lancer `docker compose -f deploy/docker-compose.yml up -d db` ({e})"
        )
    yield url


@pytest.fixture
def conn(_base_de_test: str) -> Iterator[psycopg.Connection[dict[str, Any]]]:
    with db.connect(_base_de_test) as c:
        c.execute("TRUNCATE article_version, lien, sync_etat CASCADE")
        c.commit()
        yield c
        c.rollback()


ART39 = [  # (id, etat, debut, fin) — versions réelles de CGI art. 39
    ("LEGIARTI000006307556", "MODIFIE", "1981-07-01", "1982-09-02"),
    ("LEGIARTI000006307557", "MODIFIE", "1982-09-01", "1983-07-10"),
    ("LEGIARTI000006307581", "MODIFIE", "2003-12-31", "2004-03-27"),
    ("LEGIARTI000006307582", "MODIFIE", "2004-08-31", "2004-12-31"),
    ("LEGIARTI000027518420", "MODIFIE", "2013-06-07", "2014-01-01"),
    ("LEGIARTI000027654307", "MODIFIE_MORT_NE", "2014-01-01", "2013-12-30"),
    ("LEGIARTI000028434520", "MODIFIE", "2014-01-01", "2014-12-30"),
    ("LEGIARTI000046872552", "MODIFIE", "2023-01-01", "2024-01-01"),
    ("LEGIARTI000051213250", "MODIFIE", "2025-02-16", "2026-02-21"),
    ("LEGIARTI000053542680", "ABROGE_DIFF", "2026-02-21", "2027-01-01"),
    ("LEGIARTI000053154402", "VIGUEUR_DIFF", "2027-01-01", "2999-01-01"),
]


@pytest.fixture
def art39(conn: psycopg.Connection[dict[str, Any]]) -> None:
    from legi_fixtures import article_xml

    from legi_index.repo import upsert_versions
    from legi_spider.parser import parse_article

    upsert_versions(conn, [parse_article(article_xml(i, "39", e, d, f), "f.xml") for i, e, d, f in ART39])
    conn.commit()


@pytest.fixture
def runner(monkeypatch: pytest.MonkeyPatch) -> CliRunner:
    monkeypatch.setenv("DATABASE_URL", config.test_database_url())
    return CliRunner()
