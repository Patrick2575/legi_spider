from pathlib import Path

import pytest
from legi_fixtures import CGI, P, article_xml, make_tar

from legi_index.db import Connexion
from legi_index.ingest import ArchiveHorsOrdre, appliquer, appliquer_tout
from legi_index.repo import archive_appliquee
from legi_spider.archive import ErreurLecture

GLOBAL = "Freemium_legi_global_20261108-140000.tar.gz"


def compter(conn: Connexion) -> int:
    ligne = conn.execute("select count(*) n from article_version").fetchone()
    assert ligne is not None
    return int(ligne["n"])


def test_global_puis_increment(conn: Connexion, tmp_path: Path) -> None:
    g = make_tar(
        tmp_path,
        GLOBAL,
        {
            P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml(
                "LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"
            ),
            P + CGI + "/article/x/LEGIARTI000000000002.xml": article_xml(
                "LEGIARTI000000000002", "40", "VIGUEUR", "2020-01-01", "2999-01-01"
            ),
        },
    )
    i = make_tar(
        tmp_path,
        "LEGI_20261211-214211.tar.gz",
        {
            P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml(
                "LEGIARTI000000000001", "39", "MODIFIE", "2020-01-01", "2026-12-11"
            ),
            "20261211-214211/liste_suppression_legi.dat": f"legi/x/{CGI}/article/x/LEGIARTI000000000002\n".encode(),
        },
    )
    res = appliquer_tout(conn, [i, g])
    assert [(r.fichier, r.statut, r.versions, r.suppressions) for r in res] == [
        (g.name, "appliquee", 2, 0),
        (i.name, "appliquee", 1, 1),
    ]
    assert conn.execute("select etat from article_version where id='LEGIARTI000000000001'").fetchone() == {
        "etat": "MODIFIE"
    }
    # La version supprimée par la DILA est gardée, marquée par l'incrément qui l'a retirée.
    assert compter(conn) == 2
    assert conn.execute(
        "select supprime_par from article_version where id='LEGIARTI000000000002'"
    ).fetchone() == {"supprime_par": i.name}


def test_lots_multiples(conn: Connexion, tmp_path: Path) -> None:
    fichiers = {
        P + CGI + f"/article/x/LEGIARTI00000000000{n}.xml": article_xml(
            f"LEGIARTI00000000000{n}", str(n), "VIGUEUR", "2020-01-01", "2999-01-01"
        )
        for n in range(1, 6)
    }
    assert appliquer(conn, make_tar(tmp_path, GLOBAL, fichiers), lot=2).versions == 5
    assert compter(conn) == 5


def test_rejouer_est_ignore(conn: Connexion, tmp_path: Path) -> None:
    g = make_tar(tmp_path, GLOBAL, {})
    appliquer(conn, g)
    assert appliquer(conn, g).statut == "deja_appliquee"


def test_increment_anterieur_au_global_ignore(conn: Connexion, tmp_path: Path) -> None:
    appliquer(conn, make_tar(tmp_path, GLOBAL, {}))
    i = make_tar(tmp_path, "LEGI_20261101-214211.tar.gz", {})
    assert appliquer(conn, i).statut == "anterieure_au_global"
    assert not archive_appliquee(conn, i.name)


def test_global_plus_ancien_ignore(conn: Connexion, tmp_path: Path) -> None:
    appliquer(conn, make_tar(tmp_path, GLOBAL, {}))
    ancien = make_tar(tmp_path, "Freemium_legi_global_20261008-140000.tar.gz", {})
    assert appliquer(conn, ancien).statut == "anterieure_au_global"


def test_increment_sans_global_refuse(conn: Connexion, tmp_path: Path) -> None:
    with pytest.raises(ArchiveHorsOrdre):
        appliquer(conn, make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {}))


def test_increment_anterieur_au_dernier_applique_refuse(conn: Connexion, tmp_path: Path) -> None:
    # Rejouer un vieil incrément écraserait des versions plus récentes et ferait revivre des supprimées.
    appliquer(conn, make_tar(tmp_path, GLOBAL, {}))
    appliquer(conn, make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {}))
    with pytest.raises(ArchiveHorsOrdre, match="LEGI_20261120"):
        appliquer(conn, make_tar(tmp_path, "LEGI_20261120-214211.tar.gz", {}))


def test_erreur_annule_tout(conn: Connexion, tmp_path: Path) -> None:
    g = make_tar(
        tmp_path,
        GLOBAL,
        {
            P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml(
                "LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"
            ),
            P + CGI + "/article/x/LEGIARTI000000000003.xml": b"<pas du xml",
        },
    )
    with pytest.raises(ErreurLecture):
        appliquer(conn, g, lot=1)
    assert compter(conn) == 0
    assert not archive_appliquee(conn, g.name)
