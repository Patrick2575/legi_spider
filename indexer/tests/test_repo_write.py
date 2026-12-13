from datetime import date, datetime

from legi_fixtures import article_xml

from legi_index.db import Connexion
from legi_index.repo import (
    archive_appliquee,
    delete_versions,
    dernier_global,
    marquer_appliquee,
    upsert_versions,
)
from legi_spider.archive import info_archive
from legi_spider.models import ArticleVersion
from legi_spider.parser import parse_article


def v(
    id: str,
    num: str = "39",
    debut: str = "2020-01-01",
    fin: str = "2999-01-01",
    liens: tuple[tuple[str, str, str, str], ...] = (),
) -> ArticleVersion:
    return parse_article(article_xml(id, num, "VIGUEUR", debut, fin, liens=liens), "f.xml")


def compter(conn: Connexion, table: str) -> int:
    ligne = conn.execute(f"select count(*) n from {table}").fetchone()
    assert ligne is not None
    return int(ligne["n"])


def test_upsert_puis_remplacement(conn: Connexion) -> None:
    assert (
        upsert_versions(conn, [v("LEGIARTI000000000001", liens=(("CITATION", "", "", "CGI 219, 145"),))]) == 1
    )
    assert compter(conn, "lien") == 2
    upsert_versions(
        conn, [v("LEGIARTI000000000001", fin="2025-01-01", liens=(("CITATION", "", "", "CGI 219"),))]
    )
    assert conn.execute("select date_fin from article_version").fetchone() == {"date_fin": date(2025, 1, 1)}
    assert conn.execute("select cible_texte_id, cible_num_key from lien").fetchall() == [
        {"cible_texte_id": "LEGITEXT000006069577", "cible_num_key": "219"}
    ]


def test_upsert_lot_vide(conn: Connexion) -> None:
    assert upsert_versions(conn, []) == 0


def test_delete_cascade(conn: Connexion) -> None:
    upsert_versions(conn, [v("LEGIARTI000000000001", liens=(("CITATION", "", "", "CGI 219"),))])
    assert delete_versions(conn, ["LEGIARTI000000000001", "LEGIARTI000000000099"]) == 1
    assert compter(conn, "lien") == 0


def test_sync_etat(conn: Connexion) -> None:
    assert dernier_global(conn) is None
    info = info_archive("Freemium_legi_global_20261108-140000.tar.gz")
    marquer_appliquee(conn, info)
    marquer_appliquee(conn, info_archive("LEGI_20261211-214211.tar.gz"))
    assert archive_appliquee(conn, info.fichier)
    assert not archive_appliquee(conn, "LEGI_20261212-211306.tar.gz")
    assert dernier_global(conn) == datetime(2026, 11, 8, 14)
