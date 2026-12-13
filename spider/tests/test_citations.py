from legi_spider.citations import parse_libelle, to_rows
from legi_spider.models import Lien, LienRow


def test_libelle_cgi_list() -> None:
    assert parse_libelle("CGI 39 A, 39 B, 273") == [("CGI", "39a"), ("CGI", "39b"), ("CGI", "273")]


def test_libelle_annexe_prefixe_repete() -> None:
    assert parse_libelle("CGIAN1 38 A CGIAN1 56") == [("CGIAN1", "38a"), ("CGIAN1", "56")]


def test_libelle_lpf() -> None:
    assert parse_libelle("CGI Livre des procédures fiscales L36") == [("LPF", "l36")]


def test_libelle_loi_ignore() -> None:
    assert parse_libelle("Loi 51-675 1951-05-24 art. 4") == []


def test_to_rows_legiarti() -> None:
    lien = Lien("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", "Ordonnance n°67-828 - art. 33")
    assert to_rows(lien) == [
        LienRow("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", None, lien.libelle)
    ]


def test_to_rows_libelle_sans_id() -> None:
    lien = Lien("CITATION", None, None, "CGI 39 A, 219")
    assert [(r.cible_texte_id, r.cible_num_key) for r in to_rows(lien)] == [
        ("LEGITEXT000006069577", "39a"),
        ("LEGITEXT000006069577", "219"),
    ]


def test_to_rows_modification_garde_le_texte() -> None:
    lien = Lien("MODIFICATION", "JORFTEXT000000273196", "JORFTEXT000000273196", "Loi n°2006-1771 - art. 35")
    assert to_rows(lien) == [LienRow("MODIFICATION", None, "JORFTEXT000000273196", None, lien.libelle)]
