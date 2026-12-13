"""Commandes legi-index."""

from pathlib import Path
from typing import Annotated

import typer

from legi_index import config, ingest
from legi_index import db as base
from legi_spider.download import telecharger

app = typer.Typer(help="Chargement des textes LEGI dans PostgreSQL et consultation.", no_args_is_help=True)
db_app = typer.Typer(help="Gestion de la base.", no_args_is_help=True)
app.add_typer(db_app, name="db")


@db_app.command("init")
def db_init() -> None:
    """Applique les migrations manquantes et met à jour le catalogue des textes."""
    with base.connect() as conn:
        for nom in base.migrate(conn):
            typer.echo(nom)
        base.seed_textes(conn)


def _afficher(resultats: list[ingest.Resultat]) -> None:
    for r in resultats:
        typer.echo(f"{r.fichier} : {r.statut}, {r.versions} versions, {r.suppressions} suppressions")


@app.command()
def load(chemins: Annotated[list[Path], typer.Argument(help="Archives LEGI (.tar.gz)")]) -> None:
    """Applique les archives dans l'ordre chronologique (déjà appliquées : ignorées)."""
    with base.connect() as conn:
        try:
            _afficher(ingest.appliquer_tout(conn, chemins))
        except ingest.ArchiveHorsOrdre as e:
            typer.echo(str(e))
            raise typer.Exit(1) from e


@app.command()
def sync(dest: Annotated[Path | None, typer.Option(help="Dossier des archives")] = None) -> None:
    """Télécharge les archives manquantes puis les applique (tâche nocturne)."""
    chemins = telecharger(dest or config.legi_data_dir())
    with base.connect() as conn:
        _afficher(ingest.appliquer_tout(conn, chemins))
