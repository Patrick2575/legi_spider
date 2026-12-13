"""Enregistrements neutres produits par legi-spider."""

from dataclasses import dataclass, field
from datetime import date, datetime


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


@dataclass
class ArticleVersion:
    """Une version datée d'un article."""

    id: str
    texte_id: str
    num: str
    num_key: str
    etat: str
    date_debut: date
    date_fin: date
    chemin: str
    contenu_html: str
    contenu_texte: str
    nota_texte: str
    source_fichier: str
    liens: list[Lien] = field(default_factory=list)


@dataclass(frozen=True)
class Suppression:
    """Version d'article à supprimer (liste de suppression d'un incrément)."""

    id: str


@dataclass(frozen=True)
class InfoArchive:
    """Identité d'une archive DILA, tirée de son nom de fichier."""

    fichier: str
    horodatage: datetime
    est_global: bool
