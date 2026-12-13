from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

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
