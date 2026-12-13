"""Commandes legi-spider : download, parse."""

import json
import sys
from pathlib import Path
from typing import Annotated, TextIO

import typer

from legi_spider.archive import info_archive, lire_archive
from legi_spider.download import telecharger
from legi_spider.models import vers_json
from legi_spider.textes import TEXTES, ids

app = typer.Typer(help="Lecture des archives open data de la DILA (LEGI).", no_args_is_help=True)


def _texte_ids(textes: str | None) -> set[str]:
    if textes is None:
        return ids()
    aliases = [a.strip() for a in textes.split(",") if a.strip()]
    inconnus = [a for a in aliases if a.upper() not in TEXTES]
    if inconnus:
        typer.echo(f"Alias inconnu(s) : {', '.join(inconnus)}. Alias valides : {', '.join(TEXTES)}")
        raise typer.Exit(2)
    return ids(aliases)


def _ecrire(archive: Path, texte_ids: set[str], sortie: TextIO) -> None:
    sortie.write(json.dumps(vers_json(info_archive(archive.name)), ensure_ascii=False) + "\n")
    for enregistrement in lire_archive(archive, texte_ids):
        sortie.write(json.dumps(vers_json(enregistrement), ensure_ascii=False) + "\n")


@app.command()
def parse(
    archive: Annotated[Path, typer.Argument(help="Archive .tar.gz de la DILA")],
    textes: Annotated[str | None, typer.Option(help="Alias séparés par des virgules (défaut : tous)")] = None,
    out: Annotated[Path | None, typer.Option(help="Fichier JSON Lines (défaut : sortie standard)")] = None,
) -> None:
    """Convertit une archive LEGI en JSON Lines (une ligne d'en-tête puis un enregistrement par ligne)."""
    texte_ids = _texte_ids(textes)
    if out is None:
        _ecrire(archive, texte_ids, sys.stdout)
        return
    with out.open("w", encoding="utf-8", newline="\n") as f:
        _ecrire(archive, texte_ids, f)


@app.command()
def download(
    dest: Annotated[Path, typer.Option(help="Dossier de destination")] = Path("data/legi"),
) -> None:
    """Télécharge le dernier export complet et les incréments suivants (fichiers absents seulement)."""
    for chemin in telecharger(dest):
        typer.echo(str(chemin))
