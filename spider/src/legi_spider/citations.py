"""Lecture des libellés de citation sans identifiant et conversion des liens."""

import re

from legi_spider.models import Lien, LienRow
from legi_spider.numeros import num_key
from legi_spider.textes import alias_to_id

# Du plus long au plus court : « CGI Livre des procédures fiscales » doit passer avant « CGI ».
_PREFIXES: list[tuple[str, str]] = [
    ("CGI Livre des procédures fiscales", "LPF"),
    ("Livre des procédures fiscales", "LPF"),
    ("CGIAN1", "CGIAN1"),
    ("CGIAN2", "CGIAN2"),
    ("CGIAN3", "CGIAN3"),
    ("CGIAN4", "CGIAN4"),
    ("CGI", "CGI"),
]
_MOTIF = re.compile(r"(?:^|\s)(" + "|".join(re.escape(p) for p, _ in _PREFIXES) + r")\s+")
_ALIAS = dict(_PREFIXES)


def parse_libelle(libelle: str) -> list[tuple[str, str]]:
    """Couples (alias, num_key) d'un libellé comme « CGI 39 A, 39 B » ; [] si non reconnu."""
    reperes = list(_MOTIF.finditer(libelle))
    if not reperes or reperes[0].start() != 0:
        return []
    resultat: list[tuple[str, str]] = []
    for i, m in enumerate(reperes):
        fin = reperes[i + 1].start() if i + 1 < len(reperes) else len(libelle)
        alias = _ALIAS[m.group(1)]
        for morceau in libelle[m.end() : fin].split(","):
            cle = num_key(morceau)
            if cle:
                resultat.append((alias, cle))
    return resultat


def to_rows(lien: Lien) -> list[LienRow]:
    """Lignes à stocker pour un lien : par version si identifiée, sinon par texte + numéro."""
    if lien.cible_id and lien.cible_id.startswith("LEGIARTI"):
        return [LienRow(lien.typelien, lien.cible_id, lien.cible_texte_id, None, lien.libelle)]
    if lien.typelien == "CITATION" and not lien.cible_id:
        couples = parse_libelle(lien.libelle)
        if couples:
            return [LienRow(lien.typelien, None, alias_to_id(a), cle, lien.libelle) for a, cle in couples]
    return [LienRow(lien.typelien, None, lien.cible_texte_id, None, lien.libelle)]
