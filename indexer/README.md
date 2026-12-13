# legi-index

Charge les textes LEGI lus par [`legi-spider`](../spider/README.md) dans PostgreSQL (toutes les versions datées et leurs liens) et renvoie un article **dans sa version applicable à une date**. Ce composant est le seul propriétaire du schéma de la base.

Périmètre actuel : Code général des impôts (`CGI`), ses annexes (`CGIAN1` à `CGIAN4`), Livre des procédures fiscales (`LPF`).

## Installation

```powershell
docker compose -f deploy/docker-compose.yml up -d --wait db   # PostgreSQL 17 + pgvector
pip install -e "./spider[dev]" -e "./indexer[dev]"
legi-index db init                                           # applique les migrations
```

Variables : `DATABASE_URL` (défaut `postgresql://legi:legi@localhost:5432/legi`), `LEGI_DATA_DIR` (défaut `data/legi`), `TEST_DATABASE_URL` pour les tests (défaut : base `legi_test`).

## Charger et mettre à jour

```powershell
legi-index sync                      # télécharge ce qui manque, puis applique tout dans l'ordre
legi-index load data/legi/*.tar.gz   # ou : applique des archives déjà téléchargées
```

Chaque archive est appliquée en une seule transaction et enregistrée : la rejouer ne fait rien, une erreur n'écrit rien. Un incrément ne peut être appliqué qu'après un export complet ; un incrément antérieur à l'export complet chargé est ignoré ; un incrément antérieur à la dernière archive appliquée est refusé (il écraserait des données plus récentes). `sync` est la tâche à programmer chaque nuit.

Les versions que la DILA retire (liste de suppression des incréments) ne sont pas effacées : elles sont marquées avec la date et le nom de l'archive, ne sont plus jamais proposées comme applicables, et restent consultables par leur identifiant. Une version republiée redevient active.

## Consulter

```powershell
legi-index article CGI 39 --date 2023-06-01
legi-index article LPF "L64 A" --renvois
legi-index version LEGIARTI000006302199   # une version par son identifiant, même retirée
legi-index stats
```

Règle de sélection d'une version à une date D : `date_debut ≤ D < date_fin`, hors versions jamais entrées en vigueur (`MODIFIE_MORT_NE`) ou annulées (`ANNULE`) ; si deux versions se chevauchent, la plus récente l'emporte ; s'il n'y en a aucune, la commande le dit (code de sortie 1) et ne propose jamais la version la plus proche.

Le numéro peut être saisi librement : `L64 A`, `L. 64 A` et `l64a` désignent le même article.

## Contrôle sur Légifrance

```powershell
legi-index sample --n 50 --out echantillon.csv
```

Produit 50 couples article / date tirés au hasard, avec le lien Légifrance de la version attendue. Ouvrir chaque lien, comparer le texte et les dates, remplir la colonne `conforme`.
