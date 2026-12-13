# legi-spider

Lecture des archives open data de la DILA (base **LEGI** : codes et textes consolidés) en enregistrements neutres. Ce composant ne dépend d'aucune base de données : il peut être utilisé seul, comme bibliothèque Python ou en ligne de commande.

Source : <https://echanges.dila.gouv.fr/OPENDATA/LEGI/> (Licence Ouverte 2.0, sans compte). Un export complet (`Freemium_legi_global_AAAAMMJJ-HHMMSS.tar.gz`) est publié périodiquement, puis un incrément par jour (`LEGI_AAAAMMJJ-HHMMSS.tar.gz`), qui contient aussi la liste des versions supprimées.

## Installation

```powershell
pip install -e "./spider[dev]"
```

## Ligne de commande

```powershell
# Télécharge le dernier export complet et tous les incréments suivants (fichiers déjà présents ignorés)
legi-spider download --dest data/legi

# Convertit une archive en JSON Lines, pour le CGI et le LPF seulement
legi-spider parse data/legi/LEGI_20261211-214211.tar.gz --textes CGI,LPF --out cgi_lpf.jsonl
```

Alias disponibles : `CGI`, `CGIAN1` à `CGIAN4` (annexes du CGI), `LPF`. Sans `--textes`, tous les alias sont lus.

## Bibliothèque

```python
from pathlib import Path
from legi_spider.archive import lire_archive
from legi_spider.models import ArticleVersion, Suppression
from legi_spider.textes import ids

for enregistrement in lire_archive(Path("LEGI_20261211-214211.tar.gz"), ids(["CGI"])):
    if isinstance(enregistrement, ArticleVersion):
        print(enregistrement.num, enregistrement.date_debut, enregistrement.etat)
    elif isinstance(enregistrement, Suppression):
        print("supprimée :", enregistrement.id)
```

L'archive est lue en flux, sans être décompressée sur le disque. Un fichier XML illisible lève `ErreurLecture` (attribut `membre` : le chemin du fichier dans l'archive).

## Format JSON Lines (version 1)

Encodage UTF-8, un objet JSON par ligne.

**Première ligne : l'archive.**

| Champ | Type | Contenu |
| :--- | :--- | :--- |
| `type` | `"archive"` | |
| `schema_version` | entier | `1` ; un lecteur doit refuser une autre version |
| `fichier` | texte | nom de l'archive |
| `horodatage` | texte | `AAAA-MM-JJTHH:MM:SS`, tiré du nom |
| `est_global` | booléen | `true` pour un export complet, `false` pour un incrément |

**Lignes suivantes : une version d'article…**

| Champ | Type | Contenu |
| :--- | :--- | :--- |
| `type` | `"article_version"` | |
| `id` | texte | identifiant de la version (`LEGIARTI…`) |
| `texte_id` | texte | identifiant du texte (`LEGITEXT…`) |
| `num` | texte | numéro tel que publié (`150-0 B ter`), vide si absent |
| `num_key` | texte | numéro normalisé pour la recherche (`150-0bter`) |
| `etat` | texte | état LEGI : `VIGUEUR`, `VIGUEUR_DIFF`, `MODIFIE`, `MODIFIE_MORT_NE`, `ABROGE`, `ABROGE_DIFF`, `TRANSFERE`, `ANNULE`, `PERIME`, `DISJOINT`… |
| `date_debut`, `date_fin` | texte | `AAAA-MM-JJ` ; `2999-01-01` = sans fin prévue |
| `chemin` | texte | titres des niveaux (Livre, Partie, Titre…) séparés par ` > ` |
| `contenu_html` | texte | contenu de l'article, en HTML tel que publié |
| `contenu_texte` | texte | même contenu en texte brut, un paragraphe par ligne |
| `nota_texte` | texte | nota (souvent les dates d'application), vide si absent |
| `source_fichier` | texte | chemin du fichier dans l'archive |
| `liens` | liste | liens émis par l'article : `typelien` (`CITATION`, `MODIFICATION`…), `cible_id`, `cible_texte_id` (ou `null`), `libelle` |

**…ou une suppression :** `{"type": "suppression", "id": "LEGIARTI…"}`.

Attention : une version dont la date de fin précède la date de début (`MODIFIE_MORT_NE`) n'est jamais entrée en vigueur.
