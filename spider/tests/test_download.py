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
        telecharger(tmp_path, httpx.Client(transport=httpx.MockTransport(handler)))
    assert not list(tmp_path.iterdir())
