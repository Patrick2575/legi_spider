"""Enregistrements neutres produits par legi-spider."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Lien:
    """Lien tel qu'il figure dans le XML d'un article (sens « source »)."""

    typelien: str
    cible_id: str | None
    cible_texte_id: str | None
    libelle: str


@dataclass(frozen=True)
class LienRow:
    """Lien prêt à être stocké : cible désignée par version, ou par texte + numéro."""

    typelien: str
    cible_version_id: str | None
    cible_texte_id: str | None
    cible_num_key: str | None
    libelle: str
