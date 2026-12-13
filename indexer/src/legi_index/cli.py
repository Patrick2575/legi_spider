"""Commandes legi-index."""

import csv
from datetime import date
from pathlib import Path
from typing import Annotated

import typer

from legi_index import config, ingest, repo
from legi_index import db as base
from legi_spider.download import telecharger
from legi_spider.models import ArticleVersion
from legi_spider.numeros import num_key
from legi_spider.textes import TEXTES, alias_to_id, id_to_alias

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
        try:
            _afficher(ingest.appliquer_tout(conn, chemins))
        except ingest.ArchiveHorsOrdre as e:
            typer.echo(str(e))
            raise typer.Exit(1) from e


def _entete(alias: str, v: ArticleVersion) -> str:
    return (
        f"{alias} art. {v.num} — version {v.id} ({v.etat}, du {v.date_debut.isoformat()} "
        f"au {v.date_fin.isoformat()})"
    )


def _corps(v: ArticleVersion) -> None:
    typer.echo(v.chemin)
    typer.echo("")
    typer.echo(v.contenu_texte)
    if v.nota_texte:
        typer.echo("")
        typer.echo(f"NOTA : {v.nota_texte}")
    typer.echo("")
    typer.echo(repo.LEGIFRANCE + v.id)


@app.command()
def version(version_id: Annotated[str, typer.Argument(help="Identifiant de version (LEGIARTI…)")]) -> None:
    """Affiche une version par son identifiant, même si la DILA l'a retirée depuis."""
    with base.connect() as conn:
        stockee = repo.version_par_id(conn, version_id)
    if stockee is None:
        typer.echo(f"Version inconnue : {version_id}")
        raise typer.Exit(1)
    v = stockee.version
    typer.echo(_entete(id_to_alias(v.texte_id) or v.texte_id, v))
    if stockee.supprime_le is not None:
        le = stockee.supprime_le.date().isoformat()
        typer.echo(f"Supprimée par la DILA le {le} (archive {stockee.supprime_par})")
    _corps(v)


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
        typer.echo(_entete(alias, v))
        concurrentes = repo.nombre_versions_a_date(conn, texte_id, num, d)
        if concurrentes > 1:
            typer.echo(
                f"Attention : {concurrentes} versions couvrent cette date ; la plus récente est affichée, "
                "à vérifier sur Légifrance."
            )
        _corps(v)
        if avec_renvois:
            typer.echo("")
            for r in repo.renvois(conn, v.id, d):
                cible = id_to_alias(r.texte_id) or r.texte_id
                if r.num is None:
                    typer.echo(f"→ {cible} {r.reference} : référence non reconnue dans le corpus")
                elif r.version is None:
                    typer.echo(f"→ {cible} art. {r.num} : aucune version applicable à cette date")
                else:
                    cite = "" if num_key(r.reference) == num_key(r.num) else f" (cité « {r.reference} »)"
                    typer.echo(f"→ {cible} art. {r.version.num} : {r.version.id}{cite}")


@app.command()
def stats() -> None:
    """Volumes chargés, articles applicables aujourd'hui, citations résolues, archives appliquées."""
    with base.connect() as conn:
        s = repo.statistiques(conn)
    typer.echo(f"{'Texte':<8} {'Versions':>10} {'Applicables':>12}")
    for alias, n in sorted(s["versions"].items()):
        typer.echo(f"{alias:<8} {n:>10} {s['applicables_aujourdhui'].get(alias, 0):>12}")
    typer.echo(f"Citations : {s['citations']}, non résolues : {s['citations_non_resolues']}")
    typer.echo(f"Versions retirées par la DILA (conservées) : {s['versions_supprimees']}")
    typer.echo(
        f"Archives appliquées : {len(s['archives'])}"
        + (f" (dernière : {s['archives'][-1]})" if s["archives"] else "")
    )


@app.command()
def sample(
    n: Annotated[int, typer.Option(help="Nombre de couples article / date")] = 50,
    graine: Annotated[int, typer.Option(help="Graine du tirage (reproductible)")] = 0,
    out: Annotated[Path, typer.Option(help="Fichier CSV (séparateur ;)")] = Path("echantillon.csv"),
) -> None:
    """Échantillon à contrôler à la main sur Légifrance (colonne « conforme » à remplir)."""
    with base.connect() as conn:
        lignes = repo.echantillon(conn, n, graine)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["alias", "num", "date", "version_id", "url", "conforme"])
        for e in lignes:
            w.writerow([e["alias"], e["num"], e["date"], e["version_id"], e["url"], ""])
    typer.echo(f"{len(lignes)} lignes écrites dans {out}")
