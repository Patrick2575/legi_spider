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
# « 119 et s. », « 108 et suivants » : seul le premier article est désigné nommément.
_ET_SUIVANTS = re.compile(r"\s+et\s+(?:s\.?|suivants)\s*$", re.IGNORECASE)
# « 108 à 119 » : les deux bornes ; « 39 et 40 » : les deux articles.
_SEPARATEURS = re.compile(r"\s+(?:à|et)\s+")


def parse_libelle(libelle: str) -> list[tuple[str, str]]:
    """Couples (alias, numéro cité) d'un libellé comme « CGI 39 A, 39 B » ; [] si non reconnu.

    Le numéro cité est gardé tel quel (« 170 1 », « 39 terdecies 2 ») : il peut porter une
    subdivision, que seule la comparaison avec les articles existants permet de séparer.
    """
    reperes = list(_MOTIF.finditer(libelle))
    if not reperes or reperes[0].start() != 0:
        return []
    resultat: list[tuple[str, str]] = []
    for i, m in enumerate(reperes):
        fin = reperes[i + 1].start() if i + 1 < len(reperes) else len(libelle)
        alias = _ALIAS[m.group(1)]
        for morceau in libelle[m.end() : fin].split(","):
            for reference in _SEPARATEURS.split(_ET_SUIVANTS.sub("", morceau.strip())):
                if num_key(reference):
                    resultat.append((alias, reference.strip()))
    return resultat


def to_rows(lien: Lien) -> list[LienRow]:
    """Lignes à stocker pour un lien : par version si identifiée, sinon par texte + numéro."""
    if lien.cible_id and lien.cible_id.startswith("LEGIARTI"):
        return [LienRow(lien.typelien, lien.cible_id, lien.cible_texte_id, None, lien.libelle)]
    if lien.typelien == "CITATION" and not lien.cible_id:
        couples = parse_libelle(lien.libelle)
        if couples:
            return [LienRow(lien.typelien, None, alias_to_id(a), ref, lien.libelle) for a, ref in couples]
    return [LienRow(lien.typelien, None, lien.cible_texte_id, None, lien.libelle)]
