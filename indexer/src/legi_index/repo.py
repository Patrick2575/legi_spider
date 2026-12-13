"""Accès aux données : écritures (versions, liens, état de synchronisation) et lectures.

Aucune fonction ne valide la transaction : l'appelant décide du commit.
"""

from dataclasses import astuple
from datetime import datetime

from legi_index.db import Connexion
from legi_spider.citations import to_rows
from legi_spider.models import ArticleVersion, InfoArchive

SOURCE_LEGI = "LEGI"

_UPSERT_VERSION = """
INSERT INTO article_version (id, texte_id, num, num_key, etat, date_debut, date_fin, chemin,
                             contenu_html, contenu_texte, nota_texte, source_fichier)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
  texte_id = EXCLUDED.texte_id, num = EXCLUDED.num, num_key = EXCLUDED.num_key, etat = EXCLUDED.etat,
  date_debut = EXCLUDED.date_debut, date_fin = EXCLUDED.date_fin, chemin = EXCLUDED.chemin,
  contenu_html = EXCLUDED.contenu_html, contenu_texte = EXCLUDED.contenu_texte,
  nota_texte = EXCLUDED.nota_texte, source_fichier = EXCLUDED.source_fichier
"""

_INSERT_LIEN = """
INSERT INTO lien (version_id, typelien, cible_version_id, cible_texte_id, cible_num_key, libelle)
VALUES (%s, %s, %s, %s, %s, %s)
"""


def upsert_versions(conn: Connexion, versions: list[ArticleVersion]) -> int:
    """Insère ou remplace les versions et leurs liens ; renvoie le nombre de versions écrites."""
    if not versions:
        return 0
    ids = [v.id for v in versions]
    with conn.cursor() as cur:
        cur.executemany(
            _UPSERT_VERSION,
            [
                (
                    v.id,
                    v.texte_id,
                    v.num,
                    v.num_key,
                    v.etat,
                    v.date_debut,
                    v.date_fin,
                    v.chemin,
                    v.contenu_html,
                    v.contenu_texte,
                    v.nota_texte,
                    v.source_fichier,
                )
                for v in versions
            ],
        )
        cur.execute("DELETE FROM lien WHERE version_id = ANY(%s)", (ids,))
        cur.executemany(
            _INSERT_LIEN,
            [(v.id, *astuple(row)) for v in versions for lien in v.liens for row in to_rows(lien)],
        )
    return len(versions)


def delete_versions(conn: Connexion, ids: list[str]) -> int:
    """Supprime les versions (et leurs liens) ; renvoie le nombre de versions supprimées."""
    if not ids:
        return 0
    cur = conn.execute("DELETE FROM article_version WHERE id = ANY(%s)", (ids,))
    return cur.rowcount


def archive_appliquee(conn: Connexion, fichier: str) -> bool:
    ligne = conn.execute(
        "SELECT 1 FROM sync_etat WHERE source = %s AND fichier = %s", (SOURCE_LEGI, fichier)
    ).fetchone()
    return ligne is not None


def dernier_global(conn: Connexion) -> datetime | None:
    ligne = conn.execute(
        "SELECT max(horodatage) AS h FROM sync_etat WHERE source = %s AND est_global", (SOURCE_LEGI,)
    ).fetchone()
    return ligne["h"] if ligne else None


def marquer_appliquee(conn: Connexion, info: InfoArchive) -> None:
    conn.execute(
        "INSERT INTO sync_etat (source, fichier, horodatage, est_global) VALUES (%s, %s, %s, %s)",
        (SOURCE_LEGI, info.fichier, info.horodatage, info.est_global),
    )
