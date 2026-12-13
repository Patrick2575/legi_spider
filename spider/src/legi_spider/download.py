"""Liste et téléchargement des archives LEGI publiées par la DILA."""

import re
import time
from pathlib import Path

import httpx

from legi_spider.archive import info_archive

DILA_LEGI_URL = "https://echanges.dila.gouv.fr/OPENDATA/LEGI/"
_LIEN = re.compile(r'href="([^"/?]+\.tar\.gz)"')
_DELAI = 60.0
_TENTATIVES = 5
_PAUSE = 10.0


def lister(html: str) -> list[str]:
    """Noms des fichiers .tar.gz référencés par une page d'index."""
    return list(dict.fromkeys(_LIEN.findall(html)))


def selectionner(noms: list[str]) -> list[str]:
    """L'export complet le plus récent, puis les incréments postérieurs, dans l'ordre."""
    infos = [info_archive(n) for n in noms if n.startswith(("Freemium_legi_global_", "LEGI_"))]
    globaux = [i for i in infos if i.est_global]
    if not globaux:
        raise ValueError("Aucun export complet (Freemium_legi_global_*) dans la liste")
    dernier = max(globaux, key=lambda i: i.horodatage)
    increments = sorted(
        (i for i in infos if not i.est_global and i.horodatage > dernier.horodatage),
        key=lambda i: i.horodatage,
    )
    return [dernier.fichier, *(i.fichier for i in increments)]


def _reprendre(client: httpx.Client, url: str, partiel: Path) -> None:
    """Complète partiel : reprise à sa taille (206) ou recommencement si le serveur renvoie tout (200)."""
    deja = partiel.stat().st_size if partiel.exists() else 0
    entetes = {"Range": f"bytes={deja}-"} if deja else {}
    with client.stream("GET", url, headers=entetes) as reponse:
        reponse.raise_for_status()
        mode = "ab" if reponse.status_code == 206 else "wb"
        with partiel.open(mode) as f:
            for bloc in reponse.iter_bytes():
                f.write(bloc)


def _telecharger_fichier(client: httpx.Client, url: str, cible: Path, tentatives: int, pause: float) -> None:
    """Télécharge url vers cible ; une coupure réseau est reprise là où elle s'est arrêtée."""
    partiel = cible.with_name(cible.name + ".part")
    try:
        for essai in range(1, tentatives + 1):
            try:
                _reprendre(client, url, partiel)
                break
            except httpx.TransportError:
                if essai == tentatives:
                    raise
                time.sleep(pause * essai)
        partiel.replace(cible)
    finally:
        partiel.unlink(missing_ok=True)


def telecharger(
    dest: Path,
    client: httpx.Client | None = None,
    tentatives: int = _TENTATIVES,
    pause: float = _PAUSE,
) -> list[Path]:
    """Télécharge les archives sélectionnées absentes de dest ; renvoie tous leurs chemins.

    Chaque fichier a `tentatives` essais en cas de coupure réseau, espacés de pause, 2*pause…
    """
    dest.mkdir(parents=True, exist_ok=True)
    proprietaire = client is None
    http = client or httpx.Client(follow_redirects=True, timeout=_DELAI)
    try:
        page = http.get(DILA_LEGI_URL)
        page.raise_for_status()
        chemins: list[Path] = []
        for nom in selectionner(lister(page.text)):
            cible = dest / nom
            if not cible.exists():
                _telecharger_fichier(http, DILA_LEGI_URL + nom, cible, tentatives, pause)
            chemins.append(cible)
        return chemins
    finally:
        if proprietaire:
            http.close()
