from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from legi_spider.download import lister, selectionner, telecharger

LISTING = Path(__file__).parent / "fixtures" / "listing.html"
ATTENDUS = [
    "Freemium_legi_global_20261108-140000.tar.gz",
    "LEGI_20261110-214211.tar.gz",
    "LEGI_20261211-214211.tar.gz",
]


def test_selection() -> None:
    noms = lister(LISTING.read_text(encoding="utf-8"))
    assert len(noms) == 5
    assert selectionner(noms) == ATTENDUS


def test_selection_sans_global() -> None:
    with pytest.raises(ValueError):
        selectionner(["LEGI_20261110-214211.tar.gz"])


def test_telecharger_saute_les_presents(tmp_path: Path) -> None:
    (tmp_path / ATTENDUS[0]).write_bytes(b"deja")
    appels: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        appels.append(req.url.path.rsplit("/", 1)[-1])
        if req.url.path.endswith("/LEGI/"):
            return httpx.Response(200, text=LISTING.read_text(encoding="utf-8"))
        return httpx.Response(200, content=b"tgz")

    chemins = telecharger(tmp_path, httpx.Client(transport=httpx.MockTransport(handler)))
    assert [p.name for p in chemins] == ATTENDUS
    assert ATTENDUS[0] not in appels
    assert (tmp_path / ATTENDUS[0]).read_bytes() == b"deja"
    assert (tmp_path / ATTENDUS[1]).read_bytes() == b"tgz"
    assert not list(tmp_path.glob("*.part"))


def test_telecharger_erreur_http_ne_laisse_rien(tmp_path: Path) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/LEGI/"):
            return httpx.Response(200, text=LISTING.read_text(encoding="utf-8"))
        return httpx.Response(503)

    with pytest.raises(httpx.HTTPStatusError):
        telecharger(tmp_path, httpx.Client(transport=httpx.MockTransport(handler)), pause=0)
    assert not list(tmp_path.iterdir())


class _Coupure(httpx.SyncByteStream):
    """Envoie quelques octets puis coupe la connexion, comme le serveur de la DILA."""

    def __init__(self, debut: bytes) -> None:
        self.debut = debut

    def __iter__(self) -> Iterator[bytes]:
        yield self.debut
        raise httpx.RemoteProtocolError("peer closed connection without sending complete message body")


CONTENU = b"0123456789" * 10


def _serveur(coupures: int, honore_range: bool = True) -> tuple[httpx.Client, list[str | None]]:
    """Serveur simulé : les `coupures` premières requêtes de fichier sont coupées à 30 octets."""
    plages: list[str | None] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/LEGI/"):
            return httpx.Response(200, text=LISTING.read_text(encoding="utf-8"))
        plage = req.headers.get("Range")
        plages.append(plage)
        debut = int(plage.removeprefix("bytes=").rstrip("-")) if plage and honore_range else 0
        reste = CONTENU[debut:]
        statut = 206 if debut else 200
        if len(plages) <= coupures:
            return httpx.Response(statut, stream=_Coupure(reste[:30]))
        return httpx.Response(statut, content=reste)

    return httpx.Client(transport=httpx.MockTransport(handler)), plages


def test_reprise_apres_coupure(tmp_path: Path) -> None:
    for nom in ATTENDUS[1:]:
        (tmp_path / nom).write_bytes(b"deja")
    client, plages = _serveur(coupures=2)
    telecharger(tmp_path, client, pause=0)
    assert (tmp_path / ATTENDUS[0]).read_bytes() == CONTENU
    assert plages == [None, "bytes=30-", "bytes=60-"]
    assert not list(tmp_path.glob("*.part"))


def test_reprise_serveur_sans_range_repart_de_zero(tmp_path: Path) -> None:
    for nom in ATTENDUS[1:]:
        (tmp_path / nom).write_bytes(b"deja")
    client, _ = _serveur(coupures=1, honore_range=False)
    telecharger(tmp_path, client, pause=0)
    assert (tmp_path / ATTENDUS[0]).read_bytes() == CONTENU


def test_abandon_apres_toutes_les_tentatives(tmp_path: Path) -> None:
    client, plages = _serveur(coupures=99)
    with pytest.raises(httpx.RemoteProtocolError):
        telecharger(tmp_path, client, tentatives=3, pause=0)
    assert len(plages) == 3
    assert not list(tmp_path.iterdir())
