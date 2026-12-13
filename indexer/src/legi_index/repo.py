"""Accès aux données : écritures (versions, liens, état de synchronisation) et lectures.

Aucune fonction ne valide la transaction : l'appelant décide du commit.
"""

from dataclasses import astuple, dataclass
from datetime import date, datetime

from legi_index.db import Connexion
from legi_spider.citations import to_rows
from legi_spider.models import ArticleVersion, InfoArchive
from legi_spider.numeros import num_key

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


_COLONNES = (
    "id, texte_id, num, num_key, etat, date_debut, date_fin, chemin, "
    "contenu_html, contenu_texte, nota_texte, source_fichier"
)
# Règle de sélection : version couvrant la date, hors versions jamais entrées en vigueur ou annulées ;
# en cas de chevauchement, la plus récente l'emporte.
_VERSION_A_DATE = f"""
SELECT {_COLONNES} FROM article_version
WHERE texte_id = %s AND num_key = %s AND date_debut <= %s AND %s < date_fin
  AND etat NOT IN ('MODIFIE_MORT_NE', 'ANNULE')
ORDER BY date_debut DESC, id DESC
LIMIT 1
"""


@dataclass(frozen=True)
class Renvoi:
    libelle: str
    texte_id: str
    num_key: str
    version: ArticleVersion | None


def version_a_date(conn: Connexion, texte_id: str, num: str, d: date) -> ArticleVersion | None:
    """Version de l'article applicable à la date d, ou None s'il n'y en a aucune."""
    ligne = conn.execute(_VERSION_A_DATE, (texte_id, num_key(num), d, d)).fetchone()
    return ArticleVersion(**ligne) if ligne else None


def renvois(conn: Connexion, version_id: str, d: date) -> list[Renvoi]:
    """Articles du corpus cités par la version, chacun dans sa version applicable à la date d."""
    lignes = conn.execute(
        """
        SELECT l.libelle,
               coalesce(cible.texte_id, l.cible_texte_id) AS texte_id,
               coalesce(cible.num_key, l.cible_num_key) AS num_key
        FROM lien l LEFT JOIN article_version cible ON cible.id = l.cible_version_id
        WHERE l.version_id = %s AND l.typelien = 'CITATION'
        ORDER BY l.id
        """,
        (version_id,),
    ).fetchall()
    vus: set[tuple[str, str]] = set()
    resultat: list[Renvoi] = []
    for ligne in lignes:
        cle = (ligne["texte_id"], ligne["num_key"])
        if cle[0] is None or cle[1] is None or cle in vus:
            continue
        vus.add(cle)
        resultat.append(Renvoi(ligne["libelle"], cle[0], cle[1], version_a_date(conn, cle[0], cle[1], d)))
    return resultat
