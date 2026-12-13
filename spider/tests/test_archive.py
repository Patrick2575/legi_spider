from datetime import datetime
from pathlib import Path

import pytest
from legi_fixtures import CGI, P, article_xml, make_tar

from legi_spider.archive import ErreurLecture, info_archive, lire_archive
from legi_spider.models import ArticleVersion, InfoArchive, Suppression


def test_lire_archive_filtre_et_supprime(tmp_path: Path) -> None:
    t = make_tar(
        tmp_path,
        "LEGI_20261211-214211.tar.gz",
        {
            P + CGI + "/article/LEGI/ARTI/00/LEGIARTI000000000001.xml": article_xml(
                "LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"
            ),
            P + "LEGITEXT000006072050/article/LEGI/ARTI/00/LEGIARTI000000000002.xml": b"<pas lu",
            P + CGI + "/texte/version/" + CGI + ".xml": b"<pas lu",
            "20261211-214211/liste_suppression_legi.dat": (
                f"legi/global/x/{CGI}/article/LEGI/ARTI/00/LEGIARTI000049738107\n"
                "legi/global/x/LEGITEXT000006072050/article/LEGI/ARTI/00/LEGIARTI000000000003\n"
            ).encode(),
        },
    )
    out = list(lire_archive(t, {CGI}))
    assert [type(x).__name__ for x in out] == ["ArticleVersion", "Suppression"]
    assert isinstance(out[0], ArticleVersion) and out[0].id == "LEGIARTI000000000001"
    assert out[1] == Suppression("LEGIARTI000049738107")


def test_xml_illisible(tmp_path: Path) -> None:
    t = make_tar(
        tmp_path,
        "LEGI_20261211-214211.tar.gz",
        {P + CGI + "/article/x/LEGIARTI000000000004.xml": b"<pas du xml"},
    )
    with pytest.raises(ErreurLecture) as e:
        list(lire_archive(t, {CGI}))
    assert e.value.membre.endswith("LEGIARTI000000000004.xml")


def test_info_archive() -> None:
    assert info_archive("Freemium_legi_global_20261108-140000.tar.gz") == InfoArchive(
        "Freemium_legi_global_20261108-140000.tar.gz", datetime(2026, 11, 8, 14, 0, 0), True
    )
    assert not info_archive("LEGI_20261211-214211.tar.gz").est_global
    with pytest.raises(ValueError):
        info_archive("readme.txt")
