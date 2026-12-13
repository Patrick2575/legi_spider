"""Commandes legi-index."""

from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from legi_index import config, ingest, repo
from legi_index import db as base
from legi_spider.download import telecharger
from legi_spider.textes import TEXTES, alias_to_id, id_to_alias

LEGIFRANCE = "https://www.legifrance.gouv.fr/codes/article_lc/"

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


@app.command()
def article(
    texte: Annotated[str, typer.Argument(help="Alias du texte (CGI, CGIAN1…, LPF)")],
    num: Annotated[str, typer.Argument(help='Numéro de l\'article (ex. 39, "150-0 B ter", "L64 A")')],
    date_ref: Annotated[
        str | None, typer.Option("--date", help="Date de référence AAAA-MM-JJ (défaut : aujourd'hui)")
    ] = None,
    avec_renvois: Annotated[bool, typer.Option("--renvois", help="Affiche les articles cités")] = False,
) -> None:
    """Affiche l'article dans sa version applicable à la date de référence."""
    try:
        texte_id = alias_to_id(texte)
    except KeyError:
        typer.echo(f"Alias inconnu : {texte}. Alias valides : {', '.join(TEXTES)}")
        raise typer.Exit(2) from None
    alias = texte.upper()
    d = date.fromisoformat(date_ref) if date_ref else date.today()
    with base.connect() as conn:
        v = repo.version_a_date(conn, texte_id, num, d)
        if v is None:
            typer.echo(f"Aucune version de {alias} art. {num} applicable au {d.isoformat()}.")
            raise typer.Exit(1)
        typer.echo(
            f"{alias} art. {v.num} — version {v.id} ({v.etat}, du {v.date_debut.isoformat()} "
            f"au {v.date_fin.isoformat()})"
        )
        typer.echo(v.chemin)
        typer.echo("")
        typer.echo(v.contenu_texte)
        if v.nota_texte:
            typer.echo("")
            typer.echo(f"NOTA : {v.nota_texte}")
        typer.echo("")
        typer.echo(LEGIFRANCE + v.id)
        if avec_renvois:
            typer.echo("")
            for r in repo.renvois(conn, v.id, d):
                if r.version is None:
                    typer.echo(f"→ {r.libelle} : non trouvé à cette date")
                else:
                    cible = id_to_alias(r.texte_id) or r.texte_id
                    typer.echo(f"→ {cible} art. {r.version.num} : {r.version.id}")
