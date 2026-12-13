import pytest

from legi_spider.citations import parse_libelle, to_rows
from legi_spider.models import Lien, LienRow


def test_libelle_cgi_list() -> None:
    assert parse_libelle("CGI 39 A, 39 B, 273") == [("CGI", "39 A"), ("CGI", "39 B"), ("CGI", "273")]


def test_libelle_annexe_prefixe_repete() -> None:
    assert parse_libelle("CGIAN1 38 A CGIAN1 56") == [("CGIAN1", "38 A"), ("CGIAN1", "56")]


def test_libelle_lpf() -> None:
    assert parse_libelle("CGI Livre des procédures fiscales L36") == [("LPF", "L36")]


def test_libelle_loi_ignore() -> None:
    assert parse_libelle("Loi 51-675 1951-05-24 art. 4") == []


def test_libelle_subdivision_conservee_telle_quelle() -> None:
    # « 170 1 » est l'art. 170, § 1 : la référence garde ses mots séparés pour ne pas devenir « 1701 ».
    assert parse_libelle("CGI 170 1, 39 terdecies 2") == [("CGI", "170 1"), ("CGI", "39 terdecies 2")]


@pytest.mark.parametrize(
    ("libelle", "attendu"),
    [
        ("CGI 108 à 119, 1028 à 1028 ter", ["108", "119", "1028", "1028 ter"]),
        ("CGI 119 et s.", ["119"]),
        ("CGI 231 1 et S.", ["231 1"]),
        ("CGI 223, 108 et suivants", ["223", "108"]),
        ("CGI 39 et 40", ["39", "40"]),
    ],
)
def test_libelle_plages_et_suites(libelle: str, attendu: list[str]) -> None:
    assert parse_libelle(libelle) == [("CGI", ref) for ref in attendu]


def test_to_rows_legiarti() -> None:
    lien = Lien("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", "Ordonnance n°67-828 - art. 33")
    assert to_rows(lien) == [
        LienRow("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", None, lien.libelle)
    ]


def test_to_rows_libelle_sans_id() -> None:
    lien = Lien("CITATION", None, None, "CGI 39 A, 219")
    assert [(r.cible_texte_id, r.cible_num) for r in to_rows(lien)] == [
        ("LEGITEXT000006069577", "39 A"),
        ("LEGITEXT000006069577", "219"),
    ]


def test_to_rows_modification_garde_le_texte() -> None:
    lien = Lien("MODIFICATION", "JORFTEXT000000273196", "JORFTEXT000000273196", "Loi n°2006-1771 - art. 35")
    assert to_rows(lien) == [LienRow("MODIFICATION", None, "JORFTEXT000000273196", None, lien.libelle)]
