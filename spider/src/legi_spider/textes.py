"""Catalogue des textes du périmètre : alias court, identifiant LEGI, titre."""

TEXTES: dict[str, tuple[str, str]] = {
    "CGI": ("LEGITEXT000006069577", "Code général des impôts"),
    "CGIAN1": ("LEGITEXT000006069568", "Code général des impôts, annexe I"),
    "CGIAN2": ("LEGITEXT000006069569", "Code général des impôts, annexe II"),
    "CGIAN3": ("LEGITEXT000006069574", "Code général des impôts, annexe III"),
    "CGIAN4": ("LEGITEXT000006069576", "Code général des impôts, annexe IV"),
    "LPF": ("LEGITEXT000006069583", "Livre des procédures fiscales"),
}

_PAR_ID: dict[str, str] = {texte_id: alias for alias, (texte_id, _) in TEXTES.items()}


def alias_to_id(alias: str) -> str:
    """Identifiant LEGI d'un alias (insensible à la casse) ; KeyError si inconnu."""
    return TEXTES[alias.upper()][0]


def id_to_alias(texte_id: str) -> str | None:
    """Alias d'un identifiant LEGI, ou None s'il est hors catalogue."""
    return _PAR_ID.get(texte_id)


def ids(aliases: list[str] | None = None) -> set[str]:
    """Identifiants LEGI des alias donnés (tout le catalogue si None)."""
    if aliases is None:
        return {texte_id for texte_id, _ in TEXTES.values()}
    return {alias_to_id(a) for a in aliases}
