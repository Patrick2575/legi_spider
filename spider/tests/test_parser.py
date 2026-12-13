from datetime import date
from pathlib import Path

from legi_fixtures import CGI, article_xml

from legi_spider.models import Lien
from legi_spider.parser import parse_article

FIXTURE = Path(__file__).parent / "fixtures" / "LEGIARTI000006302199.xml"


def test_parse_fichier_reel() -> None:
    v = parse_article(FIXTURE.read_bytes(), "LEGIARTI000006302199.xml")
    assert (v.id, v.num, v.num_key, v.etat) == ("LEGIARTI000006302199", "1 A", "1a", "VIGUEUR")
    assert (v.date_debut, v.date_fin) == (date(2005, 12, 31), date(2999, 1, 1))
    assert v.texte_id == CGI
    assert v.chemin.startswith("Livre premier : Assiette et liquidation de l'impôt > Première Partie")
    assert v.chemin.endswith("0I : Définition du revenu net global")
    assert v.contenu_texte.startswith("Il est établi un impôt annuel unique")
    assert len(v.contenu_texte.splitlines()) == 10
    assert "<p>" in v.contenu_html
    assert v.source_fichier == "LEGIARTI000006302199.xml"
    assert (
        Lien("CITATION", "LEGIARTI000006302215", CGI, "Code général des impôts, CGI. - art. 14 (V)")
        in v.liens
    )


def test_parse_liens_source_seulement() -> None:
    xml = article_xml(
        "LEGIARTI000000000001",
        "39",
        "VIGUEUR",
        "2020-01-01",
        "2999-01-01",
        liens=(("CITATION", "", "", "CGI 39 A, 219"),),
    )
    xml = xml.replace(
        b"</LIENS>",
        b'<LIEN cidtexte="" id="LEGIARTI000000000009" sens="cible" typelien="CITATION">x</LIEN></LIENS>',
    )
    assert parse_article(xml, "f.xml").liens == [Lien("CITATION", None, None, "CGI 39 A, 219")]


def test_parse_libelle_multiligne_normalise() -> None:
    xml = article_xml(
        "LEGIARTI000000000010",
        "39",
        "VIGUEUR",
        "2020-01-01",
        "2999-01-01",
        liens=(
            ("CITATION", "LEGIARTI000020008623", "JORFTEXT000017839505", "LOI n°2007-1824\n du 25 décembre"),
        ),
    )
    assert parse_article(xml, "f.xml").liens[0].libelle == "LOI n°2007-1824 du 25 décembre"


def test_parse_num_absent() -> None:
    xml = article_xml("LEGIARTI000000000002", "", "VIGUEUR", "2020-01-01", "2999-01-01")
    assert parse_article(xml, "f.xml").num == ""


def test_parse_nota() -> None:
    xml = article_xml(
        "LEGIARTI000000000003",
        "209",
        "VIGUEUR",
        "2024-01-01",
        "2999-01-01",
        nota="<p>Ces dispositions s'appliquent aux exercices clos à compter du 31 décembre 2024.</p>",
    )
    assert "exercices clos" in parse_article(xml, "f.xml").nota_texte


def test_parse_br_et_tableau() -> None:
    xml = article_xml(
        "LEGIARTI000000000004",
        "1",
        "VIGUEUR",
        "2024-01-01",
        "2999-01-01",
        contenu="<p>a<br/>b</p><table><tr><td>c</td></tr><tr><td>d</td></tr></table>",
    )
    assert parse_article(xml, "f.xml").contenu_texte.splitlines() == ["a", "b", "c", "d"]
