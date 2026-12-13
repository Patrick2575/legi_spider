from datetime import date

import pytest
from legi_fixtures import CGI, LPF, article_xml

from legi_index.db import Connexion
from legi_index.repo import (
    marquer_supprimees,
    nombre_versions_a_date,
    renvois,
    upsert_versions,
    version_a_date,
    version_par_id,
)
from legi_spider.archive import info_archive
from legi_spider.models import ArticleVersion
from legi_spider.parser import parse_article


@pytest.mark.parametrize(
    ("d", "attendu"),
    [
        ("2023-06-01", "LEGIARTI000046872552"),
        ("1982-09-01", "LEGIARTI000006307557"),  # chevauchement : la plus récente
        ("2014-01-01", "LEGIARTI000028434520"),  # la mort-née est écartée
        ("2026-12-12", "LEGIARTI000053542680"),  # ABROGE_DIFF encore applicable
        ("2027-06-01", "LEGIARTI000053154402"),  # VIGUEUR_DIFF à venir
        ("2004-05-01", None),  # trou : aucune version
        ("1900-01-01", None),
    ],
)
def test_version_a_date(conn: Connexion, art39: None, d: str, attendu: str | None) -> None:
    v = version_a_date(conn, CGI, "39", date.fromisoformat(d))
    assert (v.id if v else None) == attendu


def test_version_annulee_ecartee(conn: Connexion) -> None:
    upsert_versions(
        conn,
        [parse_article(article_xml("LEGIARTI000000000077", "77", "ANNULE", "2020-01-01", "2999-01-01"), "f")],
    )
    assert version_a_date(conn, CGI, "77", date(2024, 1, 1)) is None


def test_saisie_libre_du_numero(conn: Connexion) -> None:
    upsert_versions(
        conn,
        [
            parse_article(
                article_xml(
                    "LEGIARTI000000000064", "L64 A", "VIGUEUR", "2021-01-01", "2999-01-01", texte_id=LPF
                ),
                "f.xml",
            )
        ],
    )
    for saisie in ("L64 A", "L. 64 A", "l64a"):
        v = version_a_date(conn, LPF, saisie, date(2026, 1, 1))
        assert v is not None and v.id == "LEGIARTI000000000064"
        assert v.num == "L64 A"


def test_renvois_resolus_a_la_date(conn: Connexion, art39: None) -> None:
    upsert_versions(
        conn,
        [
            parse_article(
                article_xml("LEGIARTI000000000219", "219", "MODIFIE", "2020-01-01", "2024-01-01"), "f.xml"
            ),
            parse_article(
                article_xml("LEGIARTI000000000220", "219", "VIGUEUR", "2024-01-01", "2999-01-01"), "f.xml"
            ),
            parse_article(
                article_xml(
                    "LEGIARTI000000000100",
                    "209",
                    "VIGUEUR",
                    "2020-01-01",
                    "2999-01-01",
                    liens=(
                        ("CITATION", "", "", "CGI 219, 999 Z"),
                        ("CITATION", "LEGIARTI000006307556", "", "CGI art. 39"),
                        ("MODIFICATION", "JORFTEXT000000273196", "JORFTEXT000000273196", "Loi 2006-1771"),
                    ),
                ),
                "f.xml",
            ),
        ],
    )
    r = renvois(conn, "LEGIARTI000000000100", date(2023, 6, 1))
    assert [(x.reference, x.num, x.version.id if x.version else None) for x in r] == [
        ("219", "219", "LEGIARTI000000000219"),
        ("999 Z", None, None),
        ("39", "39", "LEGIARTI000046872552"),
    ]
    assert r[0].texte_id == CGI and r[1].libelle == "CGI 219, 999 Z"


def _vigueur(
    id: str, num: str, debut: str = "2020-01-01", liens: tuple[tuple[str, str, str, str], ...] = ()
) -> ArticleVersion:
    return parse_article(article_xml(id, num, "VIGUEUR", debut, "2999-01-01", liens=liens), "f.xml")


def test_renvois_subdivisions_et_plages(conn: Connexion) -> None:
    upsert_versions(
        conn,
        [
            _vigueur("LEGIARTI000000000170", "170"),
            _vigueur("LEGIARTI000000001701", "1701"),
            _vigueur("LEGIARTI000000000390", "39 terdecies"),
            _vigueur("LEGIARTI000000000102", "102"),
            _vigueur("LEGIARTI000000001021", "102 I"),
            _vigueur("LEGIARTI000000000108", "108"),
            _vigueur("LEGIARTI000000001010", "1010", debut="2024-01-01"),
            _vigueur(
                "LEGIARTI000000000001",
                "1",
                liens=(("CITATION", "", "", "CGI 170 1, 39 terdecies 2, 102 I, 108 à 119, 1010, 1701"),),
            ),
        ],
    )
    r = renvois(conn, "LEGIARTI000000000001", date(2023, 6, 1))
    assert [(x.reference, x.num, x.version.id if x.version else None) for x in r] == [
        ("170 1", "170", "LEGIARTI000000000170"),  # § 1 de l'art. 170, pas l'art. 1701
        ("39 terdecies 2", "39 terdecies", "LEGIARTI000000000390"),
        ("102 I", "102 I", "LEGIARTI000000001021"),  # « 102 I » est un article à part entière
        ("108", "108", "LEGIARTI000000000108"),
        ("119", None, None),  # absent du corpus
        ("1010", "1010", None),  # connu, mais pas encore en vigueur au 2023-06-01
        ("1701", "1701", "LEGIARTI000000001701"),
    ]


def test_nombre_versions_a_date(conn: Connexion, art39: None) -> None:
    assert nombre_versions_a_date(conn, CGI, "39", date(1982, 9, 1)) == 2
    assert nombre_versions_a_date(conn, CGI, "39", date(2023, 6, 1)) == 1
    assert nombre_versions_a_date(conn, CGI, "39", date(2004, 5, 1)) == 0


def test_version_supprimee_jamais_applicable_mais_consultable(conn: Connexion) -> None:
    upsert_versions(
        conn,
        [
            _vigueur("LEGIARTI000000000500", "500"),
            _vigueur("LEGIARTI000000000001", "1", liens=(("CITATION", "", "", "CGI 500"),)),
        ],
    )
    marquer_supprimees(conn, ["LEGIARTI000000000500"], info_archive("LEGI_20261211-214211.tar.gz"))
    assert version_a_date(conn, CGI, "500", date(2023, 6, 1)) is None
    assert nombre_versions_a_date(conn, CGI, "500", date(2023, 6, 1)) == 0
    # L'article n'existe plus que par une version supprimée : la référence n'est plus reconnue.
    assert [(r.reference, r.num) for r in renvois(conn, "LEGIARTI000000000001", date(2023, 6, 1))] == [
        ("500", None)
    ]
    stockee = version_par_id(conn, "LEGIARTI000000000500")
    assert stockee is not None and stockee.version.num == "500"
    assert stockee.supprime_par == "LEGI_20261211-214211.tar.gz"
    assert version_par_id(conn, "LEGIARTI000000009999") is None
