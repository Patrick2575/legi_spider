"""Enregistrements neutres produits par legi-spider."""

from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any

SCHEMA_VERSION = 1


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
    cible_num: str | None  # numéro tel que cité, ex. « 170 1 »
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


Enregistrement = InfoArchive | ArticleVersion | Suppression


def vers_json(obj: Enregistrement) -> dict[str, Any]:
    """Dictionnaire sérialisable en JSON (format JSON Lines, version SCHEMA_VERSION)."""
    if isinstance(obj, InfoArchive):
        return {
            "type": "archive",
            "schema_version": SCHEMA_VERSION,
            "fichier": obj.fichier,
            "horodatage": obj.horodatage.isoformat(),
            "est_global": obj.est_global,
        }
    if isinstance(obj, Suppression):
        return {"type": "suppression", "id": obj.id}
    d = asdict(obj)
    d["date_debut"] = obj.date_debut.isoformat()
    d["date_fin"] = obj.date_fin.isoformat()
    return {"type": "article_version", **d}


def depuis_json(d: dict[str, Any]) -> Enregistrement:
    """Inverse de vers_json ; ValueError si le type ou la version du format est inconnu."""
    match d.get("type"):
        case "archive":
            if d.get("schema_version") != SCHEMA_VERSION:
                raise ValueError(f"Version de format non prise en charge : {d.get('schema_version')}")
            return InfoArchive(d["fichier"], datetime.fromisoformat(d["horodatage"]), d["est_global"])
        case "suppression":
            return Suppression(d["id"])
        case "article_version":
            champs = {k: v for k, v in d.items() if k != "type"}
            champs["date_debut"] = date.fromisoformat(champs["date_debut"])
            champs["date_fin"] = date.fromisoformat(champs["date_fin"])
            champs["liens"] = [Lien(**lien) for lien in champs["liens"]]
            return ArticleVersion(**champs)
        case autre:
            raise ValueError(f"Type d'enregistrement inconnu : {autre}")
