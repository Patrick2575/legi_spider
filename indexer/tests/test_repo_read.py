from datetime import date

import pytest
from legi_fixtures import CGI, LPF, article_xml

from legi_index.db import Connexion
from legi_index.repo import renvois, upsert_versions, version_a_date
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
    assert [(x.num_key, x.version.id if x.version else None) for x in r] == [
        ("219", "LEGIARTI000000000219"),
        ("999z", None),
        ("39", "LEGIARTI000046872552"),
    ]
    assert r[0].texte_id == CGI and r[1].libelle == "CGI 219, 999 Z"
