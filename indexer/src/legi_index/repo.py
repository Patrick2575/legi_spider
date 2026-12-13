"""Accès aux données : écritures (versions, liens, état de synchronisation) et lectures.

Aucune fonction ne valide la transaction : l'appelant décide du commit.
"""

import random
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass
from datetime import date, datetime, timedelta
from typing import Any

from legi_index.db import Connexion
from legi_spider.citations import to_rows
from legi_spider.models import ArticleVersion, InfoArchive
from legi_spider.numeros import jetons, num_key
from legi_spider.textes import id_to_alias

SOURCE_LEGI = "LEGI"

_UPSERT_VERSION = """
INSERT INTO article_version (id, texte_id, num, num_key, etat, date_debut, date_fin, chemin,
                             contenu_html, contenu_texte, nota_texte, source_fichier)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
  texte_id = EXCLUDED.texte_id, num = EXCLUDED.num, num_key = EXCLUDED.num_key, etat = EXCLUDED.etat,
  date_debut = EXCLUDED.date_debut, date_fin = EXCLUDED.date_fin, chemin = EXCLUDED.chemin,
  contenu_html = EXCLUDED.contenu_html, contenu_texte = EXCLUDED.contenu_texte,
  nota_texte = EXCLUDED.nota_texte, source_fichier = EXCLUDED.source_fichier,
  supprime_le = NULL, supprime_par = NULL
"""

_INSERT_LIEN = """
INSERT INTO lien (version_id, typelien, cible_version_id, cible_texte_id, cible_num, libelle)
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


def marquer_supprimees(conn: Connexion, ids: list[str], info: InfoArchive) -> int:
    """Marque les versions retirées par l'archive, sans les effacer ; renvoie le nombre de versions marquées.

    Une version déjà marquée garde la date de sa première suppression.
    """
    if not ids:
        return 0
    cur = conn.execute(
        "UPDATE article_version SET supprime_le = %s, supprime_par = %s "
        "WHERE id = ANY(%s) AND supprime_le IS NULL",
        (info.horodatage, info.fichier, ids),
    )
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


def derniere_appliquee(conn: Connexion) -> datetime | None:
    ligne = conn.execute(
        "SELECT max(horodatage) AS h FROM sync_etat WHERE source = %s", (SOURCE_LEGI,)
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
_COUVRE_LA_DATE = """
WHERE texte_id = %s AND num_key = %s AND date_debut <= %s AND %s < date_fin
  AND etat NOT IN ('MODIFIE_MORT_NE', 'ANNULE') AND supprime_le IS NULL
"""
_VERSION_A_DATE = f"""
SELECT {_COLONNES} FROM article_version {_COUVRE_LA_DATE}
ORDER BY date_debut DESC, id DESC
LIMIT 1
"""


@dataclass(frozen=True)
class Renvoi:
    libelle: str
    reference: str  # numéro tel que cité, ex. « 170 1 »
    texte_id: str
    num: str | None  # numéro officiel de l'article désigné ; None s'il n'est pas dans le corpus
    version: ArticleVersion | None  # version applicable à la date ; None s'il n'y en a aucune


def version_a_date(conn: Connexion, texte_id: str, num: str, d: date) -> ArticleVersion | None:
    """Version de l'article applicable à la date d, ou None s'il n'y en a aucune."""
    ligne = conn.execute(_VERSION_A_DATE, (texte_id, num_key(num), d, d)).fetchone()
    return ArticleVersion(**ligne) if ligne else None


@dataclass(frozen=True)
class VersionStockee:
    """Une version telle que conservée, y compris si la DILA l'a retirée depuis."""

    version: ArticleVersion
    supprime_le: datetime | None
    supprime_par: str | None


def version_par_id(conn: Connexion, version_id: str) -> VersionStockee | None:
    """La version d'identifiant donné, supprimée ou non ; None si elle n'a jamais été chargée."""
    ligne = conn.execute(
        f"SELECT {_COLONNES}, supprime_le, supprime_par FROM article_version WHERE id = %s", (version_id,)
    ).fetchone()
    if ligne is None:
        return None
    supprime_le, supprime_par = ligne.pop("supprime_le"), ligne.pop("supprime_par")
    return VersionStockee(ArticleVersion(**ligne), supprime_le, supprime_par)


def nombre_versions_a_date(conn: Connexion, texte_id: str, num: str, d: date) -> int:
    """Nombre de versions couvrant la date d : plus d'une signale un chevauchement à vérifier."""
    ligne = conn.execute(
        f"SELECT count(*) AS n FROM article_version {_COUVRE_LA_DATE}", (texte_id, num_key(num), d, d)
    ).fetchone()
    return int(ligne["n"]) if ligne else 0


def resoudre(reference: str, nums_de_cle: Callable[[str], Iterable[str]]) -> str | None:
    """Numéro officiel de l'article désigné par une référence citée ; None s'il n'est pas dans le corpus.

    Retient le plus long début de la référence qui est, mot pour mot, le numéro d'un article :
    « 39 terdecies 2 » → 39 terdecies ; « 170 1 » → 170 et non 1701 ; « 102 I » → 102 I s'il existe.
    nums_de_cle(clé) donne les numéros officiels des articles de cette clé (voir num_key).
    """
    mots = jetons(reference)
    for k in range(len(mots), 0, -1):
        debut = mots[:k]
        for num in nums_de_cle("".join(debut)):
            if jetons(num) == debut:
                return num
    return None


def _nums_de_cle(conn: Connexion, texte_id: str) -> Callable[[str], list[str]]:
    def nums(cle: str) -> list[str]:
        lignes = conn.execute(
            "SELECT DISTINCT num FROM article_version "
            "WHERE texte_id = %s AND num_key = %s AND supprime_le IS NULL ORDER BY num",
            (texte_id, cle),
        ).fetchall()
        return [ligne["num"] for ligne in lignes]

    return nums


_CITATIONS = """
SELECT l.libelle,
       coalesce(cible.texte_id, l.cible_texte_id) AS texte_id,
       coalesce(cible.num, l.cible_num) AS reference,
       cible.num AS num_cible
FROM lien l LEFT JOIN article_version cible ON cible.id = l.cible_version_id
WHERE l.typelien = 'CITATION'
"""


def renvois(conn: Connexion, version_id: str, d: date) -> list[Renvoi]:
    """Articles du corpus cités par la version, chacun dans sa version applicable à la date d."""
    lignes = conn.execute(_CITATIONS + " AND l.version_id = %s ORDER BY l.id", (version_id,)).fetchall()
    vus: set[tuple[str, str]] = set()
    resultat: list[Renvoi] = []
    for ligne in lignes:
        texte_id, reference = ligne["texte_id"], ligne["reference"]
        if texte_id is None or reference is None:
            continue  # cible hors corpus (autre code, loi, décret)
        num = ligne["num_cible"] or resoudre(reference, _nums_de_cle(conn, texte_id))
        cle = (texte_id, num_key(num) if num else "?" + num_key(reference))
        if cle in vus:
            continue
        vus.add(cle)
        version = version_a_date(conn, texte_id, num, d) if num else None
        resultat.append(Renvoi(ligne["libelle"], reference, texte_id, num, version))
    return resultat


LEGIFRANCE = "https://www.legifrance.gouv.fr/codes/article_lc/"
_EXCLUS = "('MODIFIE_MORT_NE', 'ANNULE')"


def statistiques(conn: Connexion) -> dict[str, Any]:
    """Volumes par texte, articles applicables aujourd'hui, citations, archives appliquées."""
    aujourdhui = date.today()
    versions = {
        r["alias"]: r["n"]
        for r in conn.execute(
            "SELECT t.alias, count(av.id) AS n FROM texte t "
            "LEFT JOIN article_version av ON av.texte_id = t.id AND av.supprime_le IS NULL GROUP BY t.alias"
        ).fetchall()
    }
    applicables = {
        r["alias"]: r["n"]
        for r in conn.execute(
            "SELECT t.alias, count(DISTINCT av.num_key) AS n FROM texte t "
            "LEFT JOIN article_version av ON av.texte_id = t.id AND av.date_debut <= %s "
            f"AND %s < av.date_fin AND av.etat NOT IN {_EXCLUS} AND av.supprime_le IS NULL GROUP BY t.alias",
            (aujourdhui, aujourdhui),
        ).fetchall()
    }
    # Même résolution que renvois(), sur un index en mémoire des numéros (quelques dizaines de milliers).
    index: defaultdict[tuple[str, str], list[str]] = defaultdict(list)
    for r in conn.execute(
        "SELECT DISTINCT texte_id, num_key, num FROM article_version WHERE supprime_le IS NULL ORDER BY num"
    ):
        index[(r["texte_id"], r["num_key"])].append(r["num"])

    def depuis_index(texte_id: str) -> Callable[[str], list[str]]:
        return lambda cle: index.get((texte_id, cle), [])

    total = non_resolues = 0
    for ligne in conn.execute(_CITATIONS):
        total += 1
        texte_id, reference = ligne["texte_id"], ligne["reference"]
        resolue = ligne["num_cible"] is not None or (
            texte_id is not None
            and reference is not None
            and resoudre(reference, depuis_index(texte_id)) is not None
        )
        non_resolues += not resolue
    supprimees = conn.execute(
        "SELECT count(*) AS n FROM article_version WHERE supprime_le IS NOT NULL"
    ).fetchone()
    archives = [
        r["fichier"] for r in conn.execute("SELECT fichier FROM sync_etat ORDER BY horodatage").fetchall()
    ]
    return {
        "versions": versions,
        "applicables_aujourdhui": applicables,
        "citations": total,
        "citations_non_resolues": non_resolues,
        "versions_supprimees": int(supprimees["n"]) if supprimees else 0,
        "archives": archives,
    }


def echantillon(conn: Connexion, n: int, graine: int = 0) -> list[dict[str, str]]:
    """n couples (version, date) tirés au hasard, chacun vérifiable sur Légifrance ; reproductible."""
    aujourdhui = date.today()
    candidats = conn.execute(
        "SELECT av.id, av.texte_id, av.num, av.date_debut, least(av.date_fin, %s) AS borne "
        f"FROM article_version av WHERE av.etat NOT IN {_EXCLUS} AND av.supprime_le IS NULL AND av.num <> '' "
        "AND av.date_debut < least(av.date_fin, %s) ORDER BY av.id",
        (aujourdhui, aujourdhui),
    ).fetchall()
    hasard = random.Random(graine)
    hasard.shuffle(candidats)
    resultat: list[dict[str, str]] = []
    for c in candidats:
        if len(resultat) >= n:
            break
        jours = (c["borne"] - c["date_debut"]).days
        d = c["date_debut"] + timedelta(days=hasard.randrange(jours))
        v = version_a_date(conn, c["texte_id"], c["num"], d)
        if v is None or v.id != c["id"]:
            continue  # chevauchement : une autre version l'emporte à cette date
        resultat.append(
            {
                "alias": id_to_alias(c["texte_id"]) or c["texte_id"],
                "num": c["num"],
                "date": d.isoformat(),
                "version_id": c["id"],
                "url": LEGIFRANCE + c["id"],
            }
        )
    return resultat
