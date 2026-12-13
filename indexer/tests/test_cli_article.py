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
    assert "→ CGI 39, 999 Z : non trouvé à cette date" in r.output
