from typer.testing import CliRunner

from legi_index.cli import app
from legi_index.db import Connexion


def test_cli_article_trouve(conn: Connexion, art39: None, runner: CliRunner) -> None:
    r = runner.invoke(app, ["article", "cgi", "39", "--date", "2023-06-01"])
    assert r.exit_code == 0, r.output
    assert "CGI art. 39 — version LEGIARTI000046872552 (MODIFIE, du 2023-01-01 au 2024-01-01)" in r.output
    assert "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046872552" in r.output


def test_cli_article_trou(conn: Connexion, art39: None, runner: CliRunner) -> None:
    r = runner.invoke(app, ["article", "CGI", "39", "--date", "2004-05-01"])
    assert r.exit_code == 1
    assert "Aucune version de CGI art. 39 applicable au 2004-05-01" in r.output


def test_cli_alias_inconnu(conn: Connexion, runner: CliRunner) -> None:
    r = runner.invoke(app, ["article", "XYZ", "39"])
    assert r.exit_code == 2 and "CGIAN1" in r.output


def test_cli_article_renvois(conn: Connexion, art39: None, runner: CliRunner) -> None:
    from legi_fixtures import article_xml

    from legi_index.repo import upsert_versions
    from legi_spider.parser import parse_article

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
                    liens=(("CITATION", "", "", "CGI 39, 999 Z"),),
                ),
                "f.xml",
            )
        ],
    )
    conn.commit()
    r = runner.invoke(app, ["article", "CGI", "209", "--date", "2023-06-01", "--renvois"])
    assert r.exit_code == 0, r.output
    assert "→ CGI art. 39 : LEGIARTI000046872552" in r.output
    assert "→ CGI 999 Z : référence non reconnue dans le corpus" in r.output


def test_cli_article_chevauchement_signale(conn: Connexion, art39: None, runner: CliRunner) -> None:
    r = runner.invoke(app, ["article", "CGI", "39", "--date", "1982-09-01"])
    assert r.exit_code == 0, r.output
    assert "Attention : 2 versions couvrent cette date" in r.output
    r = runner.invoke(app, ["article", "CGI", "39", "--date", "2023-06-01"])
    assert "Attention" not in r.output


def test_cli_renvois_libelles(conn: Connexion, runner: CliRunner) -> None:
    from legi_fixtures import article_xml

    from legi_index.repo import upsert_versions
    from legi_spider.models import ArticleVersion
    from legi_spider.parser import parse_article

    def vigueur(
        id: str, num: str, debut: str, liens: tuple[tuple[str, str, str, str], ...] = ()
    ) -> ArticleVersion:
        return parse_article(article_xml(id, num, "VIGUEUR", debut, "2999-01-01", liens=liens), "f.xml")

    upsert_versions(
        conn,
        [
            vigueur("LEGIARTI000000000170", "170", "2020-01-01"),
            vigueur("LEGIARTI000000001010", "1010", "2024-01-01"),
            vigueur("LEGIARTI000000000001", "1", "2020-01-01", (("CITATION", "", "", "CGI 170 1, 1010"),)),
        ],
    )
    conn.commit()
    r = runner.invoke(app, ["article", "CGI", "1", "--date", "2023-06-01", "--renvois"])
    assert r.exit_code == 0, r.output
    assert "→ CGI art. 170 : LEGIARTI000000000170 (cité « 170 1 »)" in r.output
    assert "→ CGI art. 1010 : aucune version applicable à cette date" in r.output


def test_cli_version_par_identifiant(conn: Connexion, runner: CliRunner) -> None:
    from legi_fixtures import article_xml

    from legi_index.repo import marquer_supprimees, upsert_versions
    from legi_spider.archive import info_archive
    from legi_spider.parser import parse_article

    upsert_versions(
        conn,
        [
            parse_article(
                article_xml("LEGIARTI000000000500", "500", "VIGUEUR", "2020-01-01", "2999-01-01"), "f"
            )
        ],
    )
    marquer_supprimees(conn, ["LEGIARTI000000000500"], info_archive("LEGI_20261211-214211.tar.gz"))
    conn.commit()
    r = runner.invoke(app, ["version", "LEGIARTI000000000500"])
    assert r.exit_code == 0, r.output
    assert "CGI art. 500 — version LEGIARTI000000000500 (VIGUEUR, du 2020-01-01 au 2999-01-01)" in r.output
    assert "Supprimée par la DILA le 2026-12-11 (archive LEGI_20261211-214211.tar.gz)" in r.output
    r = runner.invoke(app, ["version", "LEGIARTI000000009999"])
    assert r.exit_code == 1 and "Version inconnue : LEGIARTI000000009999" in r.output
