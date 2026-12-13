"""Application ordonnée et idempotente des archives LEGI dans la base."""

from dataclasses import dataclass
from pathlib import Path

from legi_index import repo
from legi_index.db import Connexion
from legi_spider.archive import info_archive, lire_archive
from legi_spider.models import ArticleVersion
from legi_spider.textes import ids


@dataclass(frozen=True)
class Resultat:
    fichier: str
    statut: str  # "appliquee", "deja_appliquee" ou "anterieure_au_global"
    versions: int
    suppressions: int


class ArchiveHorsOrdre(Exception):
    """Incrément présenté sans export complet chargé, ou antérieur à la dernière archive appliquée."""


def appliquer(conn: Connexion, chemin: Path, texte_ids: set[str] | None = None, lot: int = 2000) -> Resultat:
    """Applique une archive en une seule transaction ; rien n'est écrit en cas d'erreur."""
    info = info_archive(chemin.name)
    if repo.archive_appliquee(conn, info.fichier):
        return Resultat(info.fichier, "deja_appliquee", 0, 0)
    dernier = repo.dernier_global(conn)
    if dernier is None and not info.est_global:
        raise ArchiveHorsOrdre(f"{info.fichier} : charger d'abord un export complet (Freemium_legi_global_*)")
    if dernier is not None and info.horodatage <= dernier:
        return Resultat(info.fichier, "anterieure_au_global", 0, 0)
    derniere = repo.derniere_appliquee(conn)
    if derniere is not None and info.horodatage <= derniere:
        # L'appliquer écraserait des versions plus récentes et ferait revivre des versions supprimées.
        raise ArchiveHorsOrdre(
            f"{info.fichier} : antérieure à la dernière archive appliquée ({derniere:%Y-%m-%d %H:%M:%S}) ; "
            "recharger depuis l'export complet pour l'intégrer"
        )

    try:
        versions = 0
        a_supprimer: list[str] = []
        tampon: list[ArticleVersion] = []
        for enregistrement in lire_archive(chemin, texte_ids if texte_ids is not None else ids()):
            if isinstance(enregistrement, ArticleVersion):
                tampon.append(enregistrement)
                if len(tampon) >= lot:
                    versions += repo.upsert_versions(conn, tampon)
                    tampon = []
            else:
                a_supprimer.append(enregistrement.id)
        versions += repo.upsert_versions(conn, tampon)
        suppressions = repo.marquer_supprimees(conn, a_supprimer, info)
        repo.marquer_appliquee(conn, info)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return Resultat(info.fichier, "appliquee", versions, suppressions)


def appliquer_tout(conn: Connexion, chemins: list[Path]) -> list[Resultat]:
    """Applique les archives par ordre chronologique (export complet d'abord à horodatage égal)."""

    def ordre(chemin: Path) -> tuple[object, bool]:
        info = info_archive(chemin.name)
        return (info.horodatage, not info.est_global)

    return [appliquer(conn, c) for c in sorted(chemins, key=ordre)]
