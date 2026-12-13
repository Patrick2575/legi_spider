import json
from datetime import datetime

import pytest
from legi_fixtures import article_xml

from legi_spider.models import InfoArchive, Suppression, depuis_json, vers_json
from legi_spider.parser import parse_article


def test_aller_retour_json() -> None:
    v = parse_article(
        article_xml(
            "LEGIARTI000000000001",
            "150-0 B ter",
            "VIGUEUR",
            "2020-01-01",
            "2999-01-01",
            liens=(("CITATION", "", "", "CGI 219"),),
        ),
        "f.xml",
    )
    objets: list[object] = [
        v,
        Suppression("LEGIARTI000000000002"),
        InfoArchive("LEGI_20261211-214211.tar.gz", datetime(2026, 12, 11, 21, 42, 11), False),
    ]
    for obj in objets:
        assert isinstance(obj, (type(v), Suppression, InfoArchive))
        assert depuis_json(json.loads(json.dumps(vers_json(obj), ensure_ascii=False))) == obj


def test_en_tete_porte_la_version_du_format() -> None:
    d = vers_json(InfoArchive("LEGI_20261211-214211.tar.gz", datetime(2026, 12, 11, 21, 42, 11), False))
    assert d == {
        "type": "archive",
        "schema_version": 1,
        "fichier": "LEGI_20261211-214211.tar.gz",
        "horodatage": "2026-12-11T21:42:11",
        "est_global": False,
    }


def test_version_de_format_refusee() -> None:
    with pytest.raises(ValueError):
        depuis_json(
            {
                "type": "archive",
                "schema_version": 2,
                "fichier": "x",
                "horodatage": "2026-01-01T00:00:00",
                "est_global": True,
            }
        )


def test_type_inconnu_refuse() -> None:
    with pytest.raises(ValueError):
        depuis_json({"type": "autre"})
