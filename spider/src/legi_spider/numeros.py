"""Normalisation des numéros d'article pour la recherche."""

import re

_PREFIXE = re.compile(r"^\s*(article|art\.?)\s+", re.IGNORECASE)
_TIRET_AVANT_LETTRE = re.compile(r"-(?=[a-z])")
_ESPACES_POINTS = re.compile(r"[\s.]+")


def num_key(num: str) -> str:
    """Clé de comparaison d'un numéro d'article.

    « L. 64 A » → « l64a » ; « 150-0-B ter » → « 150-0bter » ; « art. 219 » → « 219 ».
    """
    cle = _PREFIXE.sub("", num).lower()
    cle = _ESPACES_POINTS.sub("", cle)
    return _TIRET_AVANT_LETTRE.sub("", cle)
