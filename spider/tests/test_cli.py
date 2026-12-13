import json
from pathlib import Path

from legi_fixtures import CGI, LPF, P, article_xml, make_tar
from typer.testing import CliRunner

from legi_spider.cli import app


def test_cli_parse(tmp_path: Path) -> None:
    t = make_tar(
        tmp_path,
        "LEGI_20261211-214211.tar.gz",
        {
            P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml(
                "LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"
            ),
            P + LPF + "/article/x/LEGIARTI000000000005.xml": article_xml(
                "LEGIARTI000000000005", "L64", "VIGUEUR", "2020-01-01", "2999-01-01", texte_id=LPF
            ),
        },
    )
    out = tmp_path / "o.jsonl"
    r = CliRunner().invoke(app, ["parse", str(t), "--textes", "CGI", "--out", str(out)])
    assert r.exit_code == 0, r.output
    lignes = [json.loads(ligne) for ligne in out.read_text(encoding="utf-8").splitlines()]
    assert [ligne["type"] for ligne in lignes] == ["archive", "article_version"]
    assert lignes[0]["schema_version"] == 1 and lignes[1]["id"] == "LEGIARTI000000000001"


def test_cli_parse_tout_le_catalogue_sur_la_sortie(tmp_path: Path) -> None:
    t = make_tar(
        tmp_path,
        "LEGI_20261211-214211.tar.gz",
        {
            P + LPF + "/article/x/LEGIARTI000000000005.xml": article_xml(
                "LEGIARTI000000000005", "L64", "VIGUEUR", "2020-01-01", "2999-01-01", texte_id=LPF
            ),
        },
    )
    r = CliRunner().invoke(app, ["parse", str(t)])
    assert r.exit_code == 0, r.output
    assert '"LEGIARTI000000000005"' in r.output


def test_cli_parse_alias_inconnu() -> None:
    r = CliRunner().invoke(app, ["parse", "x.tar.gz", "--textes", "XYZ"])
    assert r.exit_code == 2 and "CGIAN1" in r.output
