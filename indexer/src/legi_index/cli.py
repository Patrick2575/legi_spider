"""Commandes legi-index."""

import typer

from legi_index import db as base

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
