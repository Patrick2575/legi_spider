"""Lecture en flux des archives .tar.gz de la DILA, sans extraction sur disque."""

import re
import tarfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from legi_spider.models import ArticleVersion, InfoArchive, Suppression
from legi_spider.parser import parse_article

_HORODATAGE = re.compile(r"(\d{8}-\d{6})")
_ARTICLE = re.compile(r"/(LEGITEXT\d{12})/article/.*/LEGIARTI\d{12}\.xml$")
_SUPPRESSIONS = "liste_suppression_legi.dat"
_PREFIXE_GLOBAL = "Freemium_legi_global_"


class ErreurLecture(Exception):
    """Un membre de l'archive n'a pas pu être lu."""

    def __init__(self, membre: str) -> None:
        super().__init__(f"Lecture impossible : {membre}")
        self.membre = membre


def info_archive(nom_fichier: str) -> InfoArchive:
    """Horodatage et nature (export complet ou incrément) d'après le nom du fichier."""
    nom = Path(nom_fichier).name
    m = _HORODATAGE.search(nom)
    if m is None:
        raise ValueError(f"Nom d'archive DILA non reconnu : {nom}")
    return InfoArchive(nom, datetime.strptime(m.group(1), "%Y%m%d-%H%M%S"), nom.startswith(_PREFIXE_GLOBAL))


def _suppressions(contenu: bytes, texte_ids: set[str]) -> Iterator[Suppression]:
    for ligne in contenu.decode("utf-8").splitlines():
        ligne = ligne.strip()
        if any(f"/{t}/article/" in ligne for t in texte_ids):
            yield Suppression(ligne.rsplit("/", 1)[-1])


def lire_archive(chemin: Path, texte_ids: set[str]) -> Iterator[ArticleVersion | Suppression]:
    """Versions d'articles et suppressions des textes demandés, en un seul passage."""
    with tarfile.open(chemin, "r|gz") as tf:
        for membre in tf:
            if not membre.isfile():
                continue
            m = _ARTICLE.search(membre.name)
            est_article = m is not None and m.group(1) in texte_ids
            if not est_article and not membre.name.endswith(_SUPPRESSIONS):
                continue
            fichier = tf.extractfile(membre)
            if fichier is None:
                continue
            contenu = fichier.read()
            if est_article:
                try:
                    version = parse_article(contenu, membre.name)
                except Exception as e:
                    raise ErreurLecture(membre.name) from e
                yield version
            else:
                yield from _suppressions(contenu, texte_ids)
