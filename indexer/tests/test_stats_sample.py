import csv
from datetime import date
from pathlib import Path

from conftest import ART39
from legi_fixtures import CGI, article_xml
from typer.testing import CliRunner

from legi_index.cli import app
from legi_index.db import Connexion
from legi_index.repo import echantillon, marquer_supprimees, statistiques, upsert_versions, version_a_date
from legi_spider.archive import info_archive
from legi_spider.parser import parse_article


def test_statistiques(conn: Connexion, art39: None) -> None:
    upsert_versions(
        conn,
        [
            parse_article(
                article_xml(
                    "LEGIARTI000000000100",
                    "209",
                    "VIGUEUR",
                    "2020-01-01",
                    "2999-01-01",
                    liens=(("CITATION", "", "", "CGI 39 4, 39, 999 Z"),),
                ),
                "f.xml",
            )
        ],
    )
    s = statistiques(conn)
    assert s["versions"]["CGI"] == len(ART39) + 1
    assert s["versions"]["LPF"] == 0
    assert s["applicables_aujourdhui"]["CGI"] == 2
    # « 39 4 » est l'art. 39, § 4 : résolue ; seule « 999 Z » ne l'est pas.
    assert (s["citations"], s["citations_non_resolues"]) == (3, 1)
    assert s["archives"] == []


def test_echantillon_reproductible_et_valide(conn: Connexion, art39: None) -> None:
    a, b = echantillon(conn, 5, graine=1), echantillon(conn, 5, graine=1)
    assert a == b and len(a) == 5
    for e in a:
        assert e["version_id"] != "LEGIARTI000027654307"
        v = version_a_date(conn, CGI, e["num"], date.fromisoformat(e["date"]))
        assert v is not None and v.id == e["version_id"]
        assert e["url"] == "https://www.legifrance.gouv.fr/codes/article_lc/" + e["version_id"]
        assert e["alias"] == "CGI"


def test_cli_sample_csv(conn: Connexion, art39: None, runner: CliRunner, tmp_path: Path) -> None:
    out = tmp_path / "e.csv"
    r = runner.invoke(app, ["sample", "--n", "3", "--out", str(out)])
    assert r.exit_code == 0, r.output
    assert out.read_bytes().startswith(b"\xef\xbb\xbf")
    lignes = list(csv.reader(out.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"))
    assert lignes[0] == ["alias", "num", "date", "version_id", "url", "conforme"]
    assert len(lignes) == 4 and all(ligne[5] == "" for ligne in lignes[1:])


def test_cli_stats(conn: Connexion, art39: None, runner: CliRunner) -> None:
    r = runner.invoke(app, ["stats"])
    assert r.exit_code == 0, r.output
    assert "CGI" in r.output and str(len(ART39)) in r.output
    assert "Versions retirées par la DILA (conservées) : 0" in r.output


def test_versions_supprimees_hors_statistiques_et_echantillon(conn: Connexion) -> None:
    upsert_versions(
        conn,
        [
            parse_article(
                article_xml("LEGIARTI000000000500", "500", "VIGUEUR", "2020-01-01", "2999-01-01"), "f"
            )
        ],
    )
    marquer_supprimees(conn, ["LEGIARTI000000000500"], info_archive("LEGI_20261211-214211.tar.gz"))
    s = statistiques(conn)
    assert (s["versions"]["CGI"], s["applicables_aujourdhui"]["CGI"], s["versions_supprimees"]) == (0, 0, 1)
    assert echantillon(conn, 5) == []
