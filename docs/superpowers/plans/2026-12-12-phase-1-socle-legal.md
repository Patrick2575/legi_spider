# Phase 1 — Socle légal (`spider` + `indexer`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construire deux composants autonomes : `spider`, qui lit les archives LEGI de la DILA et produit des enregistrements neutres (bibliothèque + sortie JSON Lines, sans base), et `indexer`, qui charge le CGI, ses 4 annexes et le LPF dans PostgreSQL (toutes les versions datées, liens) et renvoie un article dans sa version applicable à une date, avec ses renvois. Sans IA. Livrés en images Docker, testés en intégration continue.

**Architecture:** `spider` lit les `tar.gz` en flux (jamais décompressés sur disque), ne garde que les articles des textes demandés, les analyse (lxml) en `ArticleVersion` et signale les suppressions ; il ne connaît aucune base. `indexer` est le seul propriétaire du schéma PostgreSQL : il consomme `spider` comme bibliothèque, applique chaque archive dans une transaction unique enregistrée dans `sync_etat` (idempotence), et expose les commandes de consultation. Un article est identifié par `(texte_id, num_key)` ; chaque version est une ligne de `article_version`.

**Tech Stack:** Python 3.14 (venv racine), lxml, httpx, Typer (spider) ; psycopg 3, Typer (indexer) ; PostgreSQL 17 + pgvector (image `pgvector/pgvector:pg17`) ; Docker Compose ; GitHub Actions ; pytest.

**Spec:** [docs/superpowers/specs/2026-12-12-architecture-design.md](../specs/2026-12-12-architecture-design.md) (§ 5.2 à 5.6) et [cahier_des_charges.md](../../../cahier_des_charges.md) (§ 2.2, 2.3).

## Global Constraints

- Dépôt organisé en composants : `spider/`, `indexer/`, `deploy/` (les autres composants viendront dans les phases suivantes). Chaque composant a son `pyproject.toml`, son `src/`, ses `tests/`, son `README.md`.
- **`spider` ne dépend d'aucune base de données** et n'importe jamais `indexer`. `indexer` dépend de `spider` comme bibliothèque.
- Distributions et imports : `legi-spider` / `legi_spider` ; `legi-index` / `legi_index`. Commandes : `legi-spider` (download, parse) ; `legi-index` (db init, load, sync, article, stats, sample).
- Dépendances `spider` : `lxml>=6.0`, `httpx>=0.28`, `typer>=0.15`. Dépendances `indexer` : `legi-spider`, `psycopg[binary]>=3.2`, `typer>=0.15`. Dev : `pytest>=8`.
- Environnement de développement : `py -3.14 -m venv .venv` à la racine, puis `pip install -e "./spider[dev]" -e "./indexer[dev]"`.
- PostgreSQL via `deploy/docker-compose.yml` : service `db`, image `pgvector/pgvector:pg17`, utilisateur / mot de passe / base `legi` / `legi` / `legi`, port 5432 publié, base de test `legi_test` créée au premier démarrage.
- Variables : `DATABASE_URL` (défaut `postgresql://legi:legi@localhost:5432/legi`), `TEST_DATABASE_URL` (défaut `postgresql://legi:legi@localhost:5432/legi_test`), `LEGI_DATA_DIR` (défaut `data/legi`).
- Périmètre (alias → identifiant LEGI → titre), défini dans `spider` :
  - `CGI` → `LEGITEXT000006069577` → Code général des impôts
  - `CGIAN1` → `LEGITEXT000006069568` → Code général des impôts, annexe I
  - `CGIAN2` → `LEGITEXT000006069569` → Code général des impôts, annexe II
  - `CGIAN3` → `LEGITEXT000006069574` → Code général des impôts, annexe III
  - `CGIAN4` → `LEGITEXT000006069576` → Code général des impôts, annexe IV
  - `LPF` → `LEGITEXT000006069583` → Livre des procédures fiscales
- Source : `https://echanges.dila.gouv.fr/OPENDATA/LEGI/` — export complet `Freemium_legi_global_AAAAMMJJ-HHMMSS.tar.gz`, incréments `LEGI_AAAAMMJJ-HHMMSS.tar.gz`, liste des suppressions `liste_suppression_legi.dat` dans chaque incrément.
- `date_fin` sans fin prévue = `2999-01-01` (convention LEGI), conservée telle quelle.
- **Règle de sélection d'une version à la date D** : `date_debut <= D < date_fin`, `etat` hors `MODIFIE_MORT_NE` et `ANNULE` ; en cas de chevauchement, la version de `date_debut` la plus récente (puis `id` le plus grand) l'emporte ; aucune version → résultat vide explicite, jamais la version la plus proche.
- Format JSON Lines de `spider`, version `1` : première ligne `{"type": "archive", "schema_version": 1, "fichier": …, "horodatage": "AAAA-MM-JJTHH:MM:SS", "est_global": bool}`, puis une ligne par enregistrement : `{"type": "article_version", …champs d'ArticleVersion, dates ISO…, "liens": [{…}]}` ou `{"type": "suppression", "id": "LEGIARTI…"}`. UTF-8, caractères non ASCII conservés.
- **Garde-fous à la place d'un compilateur** (mis en place à la Task 1, appliqués à chaque tâche) :
  - **Typage statique strict** : annotations de type partout ; `mypy --strict` sur `spider/src` et `indexer/src` (stubs `lxml-stubs`), configuration `mypy.ini` à la racine.
  - **Analyse et formatage** : `ruff` (règles `E`, `F`, `W`, `I`, `B`, `UP`, `SIM`, `RUF`), configuration `ruff.toml` à la racine, longueur de ligne 110.
  - **Couverture de tests** : `pytest-cov`, seuil minimal 85 % par composant (`--cov-fail-under=85`).
  - **Crochet avant commit** : `pre-commit` (crochets locaux) exécute `ruff check`, `ruff format --check` et `mypy` ; un commit est refusé si l'un échoue.
  - **Intégration continue** : les mêmes contrôles plus la suite de tests (Task 11).
  - Dépendances de développement correspondantes dans l'extra `dev` de chaque composant : `pytest>=8`, `pytest-cov>=6`, `mypy>=1.15`, `lxml-stubs` (spider), `ruff>=0.9`, `pre-commit>=4`.
  - **Vérification d'une tâche** = tests de la tâche au vert **et** `ruff check .`, `ruff format --check .`, `mypy spider/src indexer/src` sans erreur (seulement `spider/src` tant qu'`indexer` n'existe pas).
- Aucun accès réseau dans les tests. Le dossier `data/` est ignoré par git.
- Travail sur la branche `phase-1-socle-legi`. Chaque message de commit se termine par la ligne `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Chevauchement de versions** (CGI art. 39 : `…6307556` du 1981-07-01 au 1982-09-02 et `…6307557` à partir du 1982-09-01) : au 1982-09-01, une seule version, la plus récente (`LEGIARTI000006307557`). Test : Task 9.
2. **Versions mort-nées** (`MODIFIE_MORT_NE`, fin antérieure au début, ex. `LEGIARTI000027654307` du 2014-01-01 au 2013-12-30) : jamais renvoyées ; au 2014-01-01 → `LEGIARTI000028434520`. Test : Task 9.
3. **Trou entre deux versions** (art. 39 : rien entre le 2004-03-27 et le 2004-08-31) : au 2004-05-01, « aucune version applicable », code de sortie 1, pas de version voisine. Test : Task 9.
4. **Rejouer une archive / ordre des archives** : archive déjà appliquée → ignorée ; incrément antérieur à l'export complet chargé → ignoré ; incrément sans export complet chargé → erreur explicite ; fichier XML illisible → rien n'est écrit. Test : Task 8.
5. **Saisie libre du numéro** (`L. 64 A`, `l64a`, `150-0-B ter`, `art. 219`) : retrouve le même article que la forme officielle. Tests : Task 1 et Task 9.

---

## File Structure

| Fichier | Responsabilité |
| :--- | :--- |
| `.gitignore` | `.venv/`, `data/`, caches, `*.egg-info/`, `.env` |
| `spider/pyproject.toml`, `spider/README.md` | Composant `legi-spider` ; README : usage et format JSON Lines |
| `spider/src/legi_spider/textes.py` | Catalogue des textes (alias, identifiant, titre) |
| `spider/src/legi_spider/models.py` | `Lien`, `LienRow`, `ArticleVersion`, `Suppression`, `InfoArchive` ; conversion JSON |
| `spider/src/legi_spider/numeros.py` | Normalisation des numéros (`num_key`) |
| `spider/src/legi_spider/citations.py` | Libellés de citation, conversion des liens en `LienRow` |
| `spider/src/legi_spider/parser.py` | XML d'article → `ArticleVersion` |
| `spider/src/legi_spider/archive.py` | Lecture en flux des `tar.gz` → enregistrements |
| `spider/src/legi_spider/download.py` | Liste et téléchargement des fichiers DILA |
| `spider/src/legi_spider/cli.py` | `legi-spider download`, `legi-spider parse` |
| `spider/tests/…` | Tests, fabrique de XML et d'archives, fichier réel |
| `indexer/pyproject.toml`, `indexer/README.md` | Composant `legi-index` |
| `indexer/src/legi_index/config.py` | URL de base, répertoire de données |
| `indexer/src/legi_index/db.py`, `indexer/src/legi_index/migrations/001_legi.sql` | Connexion, migrations, schéma |
| `indexer/src/legi_index/repo.py` | Écritures et lectures en base |
| `indexer/src/legi_index/ingest.py` | Application des archives |
| `indexer/src/legi_index/cli.py` | Commandes `legi-index` |
| `indexer/tests/…` | Tests sur la base `legi_test` |
| `deploy/docker-compose.yml`, `deploy/initdb/01-test-db.sql` | Base de développement et service `indexer` |
| `spider/Dockerfile`, `indexer/Dockerfile` | Images des composants |
| `.github/workflows/ci.yml` | Intégration continue |

---

### Task 1: `spider` — squelette, catalogue, numéros, citations

**Files:**
- Create: `.gitignore`, `spider/pyproject.toml`, `spider/src/legi_spider/__init__.py`, `spider/src/legi_spider/textes.py`, `spider/src/legi_spider/models.py`, `spider/src/legi_spider/numeros.py`, `spider/src/legi_spider/citations.py`
- Test: `spider/tests/test_textes.py`, `spider/tests/test_numeros.py`, `spider/tests/test_citations.py`

**Interfaces:**
- Produces:
  - `textes.TEXTES: dict[str, tuple[str, str]]` (alias → (id LEGI, titre)) ; `textes.alias_to_id(alias: str) -> str` (insensible à la casse, `KeyError` sinon) ; `textes.id_to_alias(texte_id: str) -> str | None` ; `textes.ids(aliases: list[str] | None = None) -> set[str]` (tous si `None`).
  - `models.Lien` (dataclass figée) : `typelien: str`, `cible_id: str | None`, `cible_texte_id: str | None`, `libelle: str`.
  - `models.LienRow` (dataclass figée) : `typelien: str`, `cible_version_id: str | None`, `cible_texte_id: str | None`, `cible_num_key: str | None`, `libelle: str`.
  - `numeros.num_key(num: str) -> str` : minuscules ; retire un préfixe `article` / `art.` ; supprime espaces et points ; supprime un tiret suivi d'une lettre ; conserve les tirets suivis d'un chiffre.
  - `citations.parse_libelle(libelle: str) -> list[tuple[str, str]]` : couples `(alias, num_key)`. Préfixes reconnus, du plus long au plus court : `CGI Livre des procédures fiscales` et `Livre des procédures fiscales` → `LPF` ; `CGIAN1`…`CGIAN4` → idem ; `CGI` → `CGI`. Un libellé peut répéter les préfixes ; après chaque préfixe, numéros séparés par des virgules. Sans préfixe reconnu → `[]`.
  - `citations.to_rows(lien: Lien) -> list[LienRow]` : identifiant `LEGIARTI…` → une ligne avec `cible_version_id` ; `CITATION` sans identifiant → une ligne par couple de `parse_libelle` (`cible_texte_id` = identifiant LEGI de l'alias) ; sinon une ligne qui garde `cible_texte_id` et le libellé, sans `cible_num_key`.

- [ ] **Step 1: Créer la branche et l'environnement**

```powershell
git switch -c phase-1-socle-legi
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
```
Écrire `.gitignore`, `spider/pyproject.toml` (build `setuptools`, src layout, extra `dev`, script `legi-spider = "legi_spider.cli:app"`, `py.typed`), `ruff.toml`, `mypy.ini` (`strict = True`, `python_version = 3.14`) et `.pre-commit-config.yaml` (crochets locaux `ruff check`, `ruff format --check`, `mypy spider/src` — `indexer/src` ajouté à la Task 6), puis :

```powershell
pip install -e "./spider[dev]"
pre-commit install
```
Expected : `pre-commit run --all-files` passe (aucun fichier Python encore, ou fichiers vides conformes).

- [ ] **Step 2: Écrire les tests qui échouent**

```python
def test_alias_to_id_case_insensitive():
    assert alias_to_id("cgi") == "LEGITEXT000006069577"
    assert id_to_alias("LEGITEXT000006069583") == "LPF"
    assert ids(["CGI", "LPF"]) == {"LEGITEXT000006069577", "LEGITEXT000006069583"}
    assert len(ids()) == 6

@pytest.mark.parametrize("brut,cle", [
    ("39", "39"), ("1 A", "1a"), ("L64 A", "l64a"), ("L. 64 A", "l64a"), ("l64a", "l64a"),
    ("150-0 B ter", "150-0bter"), ("150-0-B ter", "150-0bter"),
    ("38 bis-0 A bis", "38bis-0abis"), ("art. 219", "219"), ("Article 219", "219"),
])
def test_num_key(brut, cle):
    assert num_key(brut) == cle

def test_libelle_cgi_list():
    assert parse_libelle("CGI 39 A, 39 B, 273") == [("CGI", "39a"), ("CGI", "39b"), ("CGI", "273")]

def test_libelle_annexe_prefixe_repete():
    assert parse_libelle("CGIAN1 38 A CGIAN1 56") == [("CGIAN1", "38a"), ("CGIAN1", "56")]

def test_libelle_lpf():
    assert parse_libelle("CGI Livre des procédures fiscales L36") == [("LPF", "l36")]

def test_libelle_loi_ignore():
    assert parse_libelle("Loi 51-675 1951-05-24 art. 4") == []

def test_to_rows_legiarti():
    l = Lien("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", "Ordonnance n°67-828 - art. 33")
    assert to_rows(l) == [LienRow("CITATION", "LEGIARTI000006759658", "JORFTEXT000000889063", None, l.libelle)]

def test_to_rows_libelle_sans_id():
    l = Lien("CITATION", None, None, "CGI 39 A, 219")
    assert [(r.cible_texte_id, r.cible_num_key) for r in to_rows(l)] == [
        ("LEGITEXT000006069577", "39a"), ("LEGITEXT000006069577", "219")]

def test_to_rows_modification_garde_le_texte():
    l = Lien("MODIFICATION", "JORFTEXT000000273196", "JORFTEXT000000273196", "Loi n°2006-1771 - art. 35")
    assert to_rows(l) == [LienRow("MODIFICATION", None, "JORFTEXT000000273196", None, l.libelle)]
```

- [ ] **Step 3: Lancer** — `pytest spider -v` → FAIL (modules absents).
- [ ] **Step 4: Implémenter** `textes.py`, `models.py` (ces deux dataclasses), `numeros.py`, `citations.py`.
- [ ] **Step 5: Lancer** — `pytest spider -v` → PASS.
- [ ] **Step 6: Commit** — `git add .gitignore spider && git commit` ; message : `spider : catalogue des textes, numéros et citations`.

---

### Task 2: `spider` — lecture d'un XML d'article

**Files:**
- Create: `spider/src/legi_spider/parser.py`, `spider/tests/legi_fixtures.py`, `spider/tests/fixtures/LEGIARTI000006302199.xml`
- Modify: `spider/src/legi_spider/models.py`
- Test: `spider/tests/test_parser.py`

**Interfaces:**
- Consumes: `models.Lien`, `numeros.num_key`.
- Produces:
  - `models.ArticleVersion` (dataclass) : `id: str`, `texte_id: str`, `num: str`, `num_key: str`, `etat: str`, `date_debut: date`, `date_fin: date`, `chemin: str`, `contenu_html: str`, `contenu_texte: str`, `nota_texte: str`, `source_fichier: str`, `liens: list[Lien]` (défaut vide).
  - `parser.parse_article(data: bytes, source_fichier: str) -> ArticleVersion`. Correspondances : `META/META_COMMUN/ID` ; `META_SPEC/META_ARTICLE/NUM` (absent → `""`), `ETAT`, `DATE_DEBUT`, `DATE_FIN` ; `CONTEXTE/TEXTE/@cid` ; `chemin` = textes des `TITRE_TM` dans l'ordre du document joints par `" > "` ; `contenu_html` = contenu interne sérialisé de `BLOC_TEXTUEL/CONTENU` ; `contenu_texte` = même contenu en texte, un saut de ligne par `<p>`, `<br/>`, `<tr>`, `<div>`, espaces réduits, lignes vides retirées ; `nota_texte` = `NOTA/CONTENU` en texte ; `liens` = `LIENS/LIEN[@sens="source"]` uniquement (`@id` et `@cidtexte` vides → `None`, libellé aux espaces normalisés).
  - `spider/tests/legi_fixtures.py` : constantes `CGI = "LEGITEXT000006069577"`, `LPF = "LEGITEXT000006069583"`, `P = "20261211-214211/legi/global/code_et_TNC_en_vigueur/code_en_vigueur/LEGI/TEXT/00/00/06/06/95/"` ; `article_xml(id: str, num: str, etat: str, debut: str, fin: str, *, texte_id: str = CGI, chemin: tuple[str, ...] = ("Livre premier", "Chapitre premier"), contenu: str = "<p>Texte.</p>", nota: str = "", liens: tuple[tuple[str, str, str, str], ...] = ()) -> bytes` (chaque lien = `(typelien, id, cidtexte, libelle)`, `sens="source"`), qui reproduit la structure du fichier réel. Ce module est aussi importé par les tests d'`indexer`.

- [ ] **Step 1: Récupérer le fichier réel** — télécharger `https://echanges.dila.gouv.fr/OPENDATA/LEGI/LEGI_20261211-214211.tar.gz` dans un dossier temporaire hors du dépôt, en extraire le membre se terminant par `LEGITEXT000006069577/article/LEGI/ARTI/00/00/06/30/21/LEGIARTI000006302199.xml` vers `spider/tests/fixtures/LEGIARTI000006302199.xml`. Si l'incrément n'est plus en ligne, prendre ce fichier dans l'export complet.
- [ ] **Step 2: Écrire les tests qui échouent**

```python
def test_parse_fichier_reel():
    v = parse_article(FIXTURE.read_bytes(), "LEGIARTI000006302199.xml")
    assert (v.id, v.num, v.num_key, v.etat) == ("LEGIARTI000006302199", "1 A", "1a", "VIGUEUR")
    assert (v.date_debut, v.date_fin) == (date(2005, 12, 31), date(2999, 1, 1))
    assert v.texte_id == CGI
    assert v.chemin.startswith("Livre premier : Assiette et liquidation de l'impôt > Première Partie")
    assert v.chemin.endswith("0I : Définition du revenu net global")
    assert v.contenu_texte.startswith("Il est établi un impôt annuel unique")
    assert len(v.contenu_texte.splitlines()) == 10
    assert "<p>" in v.contenu_html

def test_parse_liens_source_seulement():
    xml = article_xml("LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01",
                      liens=(("CITATION", "", "", "CGI 39 A, 219"),))
    xml = xml.replace(b"</LIENS>", b'<LIEN cidtexte="" id="LEGIARTI000000000009" sens="cible" typelien="CITATION">x</LIEN></LIENS>')
    assert parse_article(xml, "f.xml").liens == [Lien("CITATION", None, None, "CGI 39 A, 219")]

def test_parse_num_absent():
    xml = article_xml("LEGIARTI000000000002", "", "VIGUEUR", "2020-01-01", "2999-01-01")
    assert parse_article(xml, "f.xml").num == ""

def test_parse_nota():
    xml = article_xml("LEGIARTI000000000003", "209", "VIGUEUR", "2024-01-01", "2999-01-01",
                      nota="<p>Ces dispositions s'appliquent aux exercices clos à compter du 31 décembre 2024.</p>")
    assert "exercices clos" in parse_article(xml, "f.xml").nota_texte
```

- [ ] **Step 3: Lancer** — `pytest spider/tests/test_parser.py -v` → FAIL.
- [ ] **Step 4: Implémenter** `parse_article` (lxml `etree.fromstring`) et `legi_fixtures.py`.
- [ ] **Step 5: Lancer** → PASS.
- [ ] **Step 6: Commit** — `spider : lecture des fichiers XML d'articles`.

---

### Task 3: `spider` — lecture en flux des archives

**Files:**
- Create: `spider/src/legi_spider/archive.py`
- Modify: `spider/src/legi_spider/models.py`, `spider/tests/legi_fixtures.py`
- Test: `spider/tests/test_archive.py`

**Interfaces:**
- Consumes: `parser.parse_article`.
- Produces:
  - `models.Suppression` (dataclass figée) : `id: str`. `models.InfoArchive` (dataclass figée) : `fichier: str`, `horodatage: datetime`, `est_global: bool`.
  - `archive.info_archive(nom_fichier: str) -> InfoArchive` : horodatage tiré du motif `AAAAMMJJ-HHMMSS` (`ValueError` sinon) ; `est_global` si le nom commence par `Freemium_legi_global_`.
  - `archive.ErreurLecture(Exception)` : attributs `membre: str` et cause chaînée.
  - `archive.lire_archive(chemin: Path, texte_ids: set[str]) -> Iterator[ArticleVersion | Suppression]` : un seul passage en flux (`tarfile.open(chemin, "r|gz")`) ; pour chaque membre correspondant à `/(LEGITEXT\d{12})/article/.*/LEGIARTI\d{12}\.xml$` dont le texte est dans `texte_ids`, produit `parse_article(contenu, nom_membre)` (toute exception → `ErreurLecture`) ; pour un membre se terminant par `liste_suppression_legi.dat`, produit une `Suppression` par ligne contenant `/<texte_id>/article/` d'un texte de `texte_ids` (identifiant = dernier segment) ; tout autre membre est ignoré sans être lu.
  - `legi_fixtures.make_tar(dossier: Path, nom: str, fichiers: dict[str, bytes]) -> Path`.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_lire_archive_filtre_et_supprime(tmp_path):
    t = make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {
        P + CGI + "/article/LEGI/ARTI/00/LEGIARTI000000000001.xml": article_xml("LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"),
        P + "LEGITEXT000006072050/article/LEGI/ARTI/00/LEGIARTI000000000002.xml": b"<pas lu",
        P + CGI + "/texte/version/" + CGI + ".xml": b"<pas lu",
        "20261211-214211/liste_suppression_legi.dat": (
            f"legi/global/x/{CGI}/article/LEGI/ARTI/00/LEGIARTI000049738107\n"
            "legi/global/x/LEGITEXT000006072050/article/LEGI/ARTI/00/LEGIARTI000000000003\n").encode(),
    })
    out = list(lire_archive(t, {CGI}))
    assert [type(x).__name__ for x in out] == ["ArticleVersion", "Suppression"]
    assert out[0].id == "LEGIARTI000000000001" and out[1] == Suppression("LEGIARTI000049738107")

def test_xml_illisible(tmp_path):
    t = make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {P + CGI + "/article/x/LEGIARTI000000000004.xml": b"<pas du xml"})
    with pytest.raises(ErreurLecture) as e:
        list(lire_archive(t, {CGI}))
    assert e.value.membre.endswith("LEGIARTI000000000004.xml")

def test_info_archive():
    assert info_archive("Freemium_legi_global_20261108-140000.tar.gz") == InfoArchive(
        "Freemium_legi_global_20261108-140000.tar.gz", datetime(2026, 11, 8, 14, 0, 0), True)
    assert not info_archive("LEGI_20261211-214211.tar.gz").est_global
```

- [ ] **Step 2: Lancer** — `pytest spider/tests/test_archive.py -v` → FAIL.
- [ ] **Step 3: Implémenter** `archive.py` (bibliothèque standard `tarfile`, aucun fichier extrait sur disque) et `make_tar`.
- [ ] **Step 4: Lancer** → PASS.
- [ ] **Step 5: Commit** — `spider : lecture en flux des archives`.

---

### Task 4: `spider` — téléchargement depuis la DILA

**Files:**
- Create: `spider/src/legi_spider/download.py`, `spider/tests/fixtures/listing.html`
- Test: `spider/tests/test_download.py`

**Interfaces:**
- Consumes: `archive.info_archive`.
- Produces:
  - `download.DILA_LEGI_URL = "https://echanges.dila.gouv.fr/OPENDATA/LEGI/"`.
  - `download.lister(html: str) -> list[str]` : noms des liens se terminant par `.tar.gz`.
  - `download.selectionner(noms: list[str]) -> list[str]` : l'export complet le plus récent, puis les incréments `LEGI_*` d'horodatage strictement supérieur, triés ; `ValueError` si aucun export complet.
  - `download.telecharger(dest: Path, client: httpx.Client | None = None) -> list[Path]` : lit la page, télécharge en flux les fichiers sélectionnés absents de `dest` (fichier `.part` renommé à la fin), renvoie les chemins de tous les fichiers sélectionnés, dans l'ordre.

- [ ] **Step 1: Créer la fixture** `listing.html` : page d'index avec les liens `../`, `readme.txt`, `Freemium_legi_global_20261008-140000.tar.gz`, `Freemium_legi_global_20261108-140000.tar.gz`, `LEGI_20261107-214211.tar.gz`, `LEGI_20261110-214211.tar.gz`, `LEGI_20261211-214211.tar.gz`.
- [ ] **Step 2: Écrire les tests qui échouent**

```python
def test_selection():
    noms = lister(LISTING.read_text(encoding="utf-8"))
    assert len(noms) == 5
    assert selectionner(noms) == ["Freemium_legi_global_20261108-140000.tar.gz",
                                  "LEGI_20261110-214211.tar.gz", "LEGI_20261211-214211.tar.gz"]

def test_selection_sans_global():
    with pytest.raises(ValueError):
        selectionner(["LEGI_20261110-214211.tar.gz"])

def test_telecharger_saute_les_presents(tmp_path):
    (tmp_path / "Freemium_legi_global_20261108-140000.tar.gz").write_bytes(b"deja")
    appels = []
    def handler(req):
        appels.append(req.url.path.rsplit("/", 1)[-1])
        if req.url.path.endswith("/LEGI/"):
            return httpx.Response(200, text=LISTING.read_text(encoding="utf-8"))
        return httpx.Response(200, content=b"tgz")
    chemins = telecharger(tmp_path, httpx.Client(transport=httpx.MockTransport(handler)))
    assert [p.name for p in chemins] == ["Freemium_legi_global_20261108-140000.tar.gz",
                                         "LEGI_20261110-214211.tar.gz", "LEGI_20261211-214211.tar.gz"]
    assert "Freemium_legi_global_20261108-140000.tar.gz" not in appels
    assert not list(tmp_path.glob("*.part"))
```

- [ ] **Step 3: Lancer** — `pytest spider/tests/test_download.py -v` → FAIL.
- [ ] **Step 4: Implémenter** `download.py` (httpx en flux, `follow_redirects=True`, délai 60 s).
- [ ] **Step 5: Lancer** → PASS.
- [ ] **Step 6: Commit** — `spider : téléchargement des exports LEGI`.

---

### Task 5: `spider` — format JSON Lines et commandes

**Files:**
- Create: `spider/src/legi_spider/cli.py`, `spider/README.md`
- Modify: `spider/src/legi_spider/models.py`
- Test: `spider/tests/test_jsonl.py`, `spider/tests/test_cli.py`

**Interfaces:**
- Consumes: `archive.lire_archive`, `archive.info_archive`, `download.telecharger`, `textes.ids`.
- Produces:
  - `models.SCHEMA_VERSION = 1` ; `models.vers_json(obj: InfoArchive | ArticleVersion | Suppression) -> dict` et `models.depuis_json(d: dict) -> InfoArchive | ArticleVersion | Suppression`, selon le format des Global Constraints (`depuis_json` refuse un `schema_version` différent avec `ValueError`).
  - CLI `legi-spider parse ARCHIVE [--textes CGI,LPF] [--out FICHIER]` : écrit la ligne d'en-tête puis une ligne par enregistrement (sortie standard par défaut, UTF-8) ; `--textes` absent = tout le catalogue ; alias inconnu → message listant les alias valides, code 2.
  - CLI `legi-spider download [--dest CHEMIN]` : affiche les fichiers présents et téléchargés.
  - `spider/README.md` : installation, deux commandes, exemple d'utilisation en bibliothèque (`lire_archive`), description champ par champ du format JSON Lines.

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_aller_retour_json():
    v = parse_article(article_xml("LEGIARTI000000000001", "150-0 B ter", "VIGUEUR", "2020-01-01", "2999-01-01",
                                  liens=(("CITATION", "", "", "CGI 219"),)), "f.xml")
    for obj in (v, Suppression("LEGIARTI000000000002"),
                InfoArchive("LEGI_20261211-214211.tar.gz", datetime(2026, 12, 11, 21, 42, 11), False)):
        assert depuis_json(json.loads(json.dumps(vers_json(obj), ensure_ascii=False))) == obj

def test_version_de_format_refusee():
    with pytest.raises(ValueError):
        depuis_json({"type": "archive", "schema_version": 2, "fichier": "x", "horodatage": "2026-01-01T00:00:00", "est_global": True})

def test_cli_parse(tmp_path):
    t = make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {
        P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml("LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"),
        P + LPF + "/article/x/LEGIARTI000000000005.xml": article_xml("LEGIARTI000000000005", "L64", "VIGUEUR", "2020-01-01", "2999-01-01", texte_id=LPF)})
    out = tmp_path / "o.jsonl"
    r = CliRunner().invoke(app, ["parse", str(t), "--textes", "CGI", "--out", str(out)])
    assert r.exit_code == 0
    lignes = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert [l["type"] for l in lignes] == ["archive", "article_version"]
    assert lignes[0]["schema_version"] == 1 and lignes[1]["id"] == "LEGIARTI000000000001"

def test_cli_parse_alias_inconnu(tmp_path):
    r = CliRunner().invoke(app, ["parse", "x.tar.gz", "--textes", "XYZ"])
    assert r.exit_code == 2 and "CGIAN1" in r.output
```

- [ ] **Step 2: Lancer** — `pytest spider -v` → FAIL sur les nouveaux tests.
- [ ] **Step 3: Implémenter** `vers_json`, `depuis_json`, `cli.py`, `README.md`.
- [ ] **Step 4: Lancer** — `pytest spider -v` → PASS ; puis contrôle réel : `legi-spider parse <incrément téléchargé à la Task 2> --textes CGI --out data/cgi.jsonl` produit une ligne d'en-tête et plusieurs milliers de lignes `article_version`.
- [ ] **Step 5: Commit** — `spider : format JSON Lines et commandes`.

---

### Task 6: `indexer` — squelette, base Docker, migrations

**Files:**
- Create: `indexer/pyproject.toml`, `indexer/src/legi_index/__init__.py`, `indexer/src/legi_index/config.py`, `indexer/src/legi_index/db.py`, `indexer/src/legi_index/migrations/001_legi.sql`, `indexer/src/legi_index/cli.py`, `indexer/tests/conftest.py`, `deploy/docker-compose.yml`, `deploy/initdb/01-test-db.sql`
- Test: `indexer/tests/test_db.py`

**Interfaces:**
- Consumes: `legi_spider.textes.TEXTES`.
- Produces:
  - `config.database_url() -> str`, `config.test_database_url() -> str`, `config.legi_data_dir() -> Path`.
  - `db.connect(url: str | None = None) -> psycopg.Connection` (row factory `dict_row`).
  - `db.migrate(conn) -> list[str]` : applique dans l'ordre les fichiers `migrations/*.sql` absents de `schema_migrations`, renvoie les noms appliqués.
  - `db.seed_textes(conn) -> None` : insère / met à jour les lignes de `texte` depuis `legi_spider.textes.TEXTES`.
  - Fixture `conn` : base de test, schéma `public` recréé une fois par session puis `migrate` + `seed_textes` ; `TRUNCATE article_version, lien, sync_etat CASCADE` avant chaque test ; si la base est injoignable, échec avec le message « PostgreSQL injoignable : lancer `docker compose -f deploy/docker-compose.yml up -d db` ».
  - CLI : application Typer `app` (script `legi-index = "legi_index.cli:app"`), commande `legi-index db init` (migrate + seed, affiche les migrations appliquées).
- Schéma `001_legi.sql` :

```sql
CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE texte (id text PRIMARY KEY, alias text NOT NULL UNIQUE, titre text NOT NULL);
CREATE TABLE article_version (
  id text PRIMARY KEY,
  texte_id text NOT NULL REFERENCES texte(id),
  num text NOT NULL,
  num_key text NOT NULL,
  etat text NOT NULL,
  date_debut date NOT NULL,
  date_fin date NOT NULL,
  chemin text NOT NULL,
  contenu_html text NOT NULL,
  contenu_texte text NOT NULL,
  nota_texte text NOT NULL DEFAULT '',
  source_fichier text NOT NULL
);
CREATE INDEX article_version_lookup ON article_version (texte_id, num_key, date_debut);
CREATE TABLE lien (
  id bigserial PRIMARY KEY,
  version_id text NOT NULL REFERENCES article_version(id) ON DELETE CASCADE,
  typelien text NOT NULL,
  cible_version_id text,
  cible_texte_id text,
  cible_num_key text,
  libelle text NOT NULL
);
CREATE INDEX lien_version ON lien (version_id);
CREATE TABLE sync_etat (
  source text NOT NULL,
  fichier text NOT NULL,
  horodatage timestamp NOT NULL,
  est_global boolean NOT NULL,
  applique_le timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, fichier)
);
```

- [ ] **Step 1: Démarrer la base** — écrire `deploy/docker-compose.yml` (service `db`, volume nommé `pgdata`, montage `./initdb:/docker-entrypoint-initdb.d:ro`) et `deploy/initdb/01-test-db.sql` (`CREATE DATABASE legi_test;`).

```powershell
docker compose -f deploy/docker-compose.yml up -d db
docker compose -f deploy/docker-compose.yml exec db psql -U legi -c "\l"
```
Expected : les bases `legi` et `legi_test` apparaissent. Puis écrire `indexer/pyproject.toml` et `pip install -e "./indexer[dev]"`.

- [ ] **Step 2: Écrire les tests qui échouent** — `indexer/tests/test_db.py`

```python
def test_migrate_creates_tables(conn):
    rows = conn.execute("select table_name from information_schema.tables where table_schema='public'").fetchall()
    assert {"texte", "article_version", "lien", "sync_etat", "schema_migrations"} <= {r["table_name"] for r in rows}

def test_migrate_is_idempotent(conn):
    assert db.migrate(conn) == []

def test_seed_textes(conn):
    rows = conn.execute("select alias from texte order by alias").fetchall()
    assert [r["alias"] for r in rows] == ["CGI", "CGIAN1", "CGIAN2", "CGIAN3", "CGIAN4", "LPF"]
```

- [ ] **Step 3: Lancer** — `pytest indexer/tests/test_db.py -v` → FAIL.
- [ ] **Step 4: Implémenter** `config.py`, `db.py`, la migration, la fixture `conn`, la commande `db init`.
- [ ] **Step 5: Lancer** → PASS ; puis `legi-index db init` → affiche `001_legi.sql` ; une seconde exécution n'affiche rien.
- [ ] **Step 6: Commit** — `indexer : base Docker, schéma et migrations`.

---

### Task 7: `indexer` — écritures en base

**Files:**
- Create: `indexer/src/legi_index/repo.py`
- Test: `indexer/tests/test_repo_write.py`

**Interfaces:**
- Consumes: `legi_spider.models.ArticleVersion`, `legi_spider.models.InfoArchive`, `legi_spider.archive.info_archive`, `legi_spider.citations.to_rows`, fixture `conn`, `legi_spider.parser.parse_article`, `legi_fixtures.article_xml` (importé depuis `spider/tests` : ajouter ce dossier au `pythonpath` de pytest dans `indexer/pyproject.toml`).
- Produces (aucune fonction ne valide la transaction, l'appelant décide) :
  - `repo.upsert_versions(conn, versions: list[ArticleVersion]) -> int` : insère ou remplace (`ON CONFLICT (id) DO UPDATE` sur toutes les colonnes), supprime puis réinsère les lignes `lien` (via `to_rows`) ; renvoie le nombre de versions écrites.
  - `repo.delete_versions(conn, ids: list[str]) -> int` : nombre de versions supprimées (liens en cascade).
  - `repo.archive_appliquee(conn, fichier: str) -> bool`, `repo.dernier_global(conn) -> datetime | None`, `repo.marquer_appliquee(conn, info: InfoArchive) -> None` (source `"LEGI"`).

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def v(id, num="39", debut="2020-01-01", fin="2999-01-01", liens=()):
    return parse_article(article_xml(id, num, "VIGUEUR", debut, fin, liens=liens), "f.xml")

def test_upsert_puis_remplacement(conn):
    upsert_versions(conn, [v("LEGIARTI000000000001", liens=(("CITATION", "", "", "CGI 219, 145"),))])
    upsert_versions(conn, [v("LEGIARTI000000000001", fin="2025-01-01", liens=(("CITATION", "", "", "CGI 219"),))])
    assert conn.execute("select date_fin from article_version").fetchone()["date_fin"] == date(2025, 1, 1)
    assert conn.execute("select count(*) n from lien").fetchone()["n"] == 1

def test_delete_cascade(conn):
    upsert_versions(conn, [v("LEGIARTI000000000001", liens=(("CITATION", "", "", "CGI 219"),))])
    assert delete_versions(conn, ["LEGIARTI000000000001", "LEGIARTI000000000099"]) == 1
    assert conn.execute("select count(*) n from lien").fetchone()["n"] == 0

def test_sync_etat(conn):
    assert dernier_global(conn) is None
    info = info_archive("Freemium_legi_global_20261108-140000.tar.gz")
    marquer_appliquee(conn, info)
    assert archive_appliquee(conn, info.fichier)
    assert dernier_global(conn) == datetime(2026, 11, 8, 14)
```

- [ ] **Step 2: Lancer** — `pytest indexer/tests/test_repo_write.py -v` → FAIL.
- [ ] **Step 3: Implémenter** avec `cursor.executemany` (psycopg 3).
- [ ] **Step 4: Lancer** → PASS.
- [ ] **Step 5: Commit** — `indexer : écriture des versions, liens et état de synchronisation`.

---

### Task 8: `indexer` — application des archives (`load`, `sync`)

**Files:**
- Create: `indexer/src/legi_index/ingest.py`
- Modify: `indexer/src/legi_index/cli.py`
- Test: `indexer/tests/test_ingest.py`

**Interfaces:**
- Consumes: `legi_spider.archive.lire_archive`, `legi_spider.archive.info_archive`, `legi_spider.archive.ErreurLecture`, `legi_spider.download.telecharger`, `legi_spider.textes.ids`, fonctions de `repo` (Task 7).
- Produces:
  - `ingest.Resultat` (dataclass) : `fichier: str`, `statut: str` (`"appliquee"`, `"deja_appliquee"`, `"anterieure_au_global"`), `versions: int`, `suppressions: int`.
  - `ingest.ArchiveHorsOrdre(Exception)` : incrément présenté sans export complet chargé.
  - `ingest.appliquer(conn, chemin: Path, texte_ids: set[str] | None = None, lot: int = 2000) -> Resultat` (`None` = tout le catalogue) : vérifie l'ordre ; consomme `lire_archive` en un passage ; écrit les versions par lots de `lot` ; applique les suppressions collectées après les écritures ; marque l'archive ; `conn.commit()`. En cas d'erreur : `conn.rollback()`, l'exception remonte.
  - `ingest.appliquer_tout(conn, chemins: list[Path]) -> list[Resultat]` : trie par horodatage (à égalité, l'export complet d'abord) puis applique.
  - CLI `legi-index load CHEMINS...` (une ligne par archive : `fichier : statut, N versions, M suppressions`) et `legi-index sync [--dest CHEMIN]` (= `telecharger` puis `appliquer_tout` ; c'est la tâche nocturne).

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_global_puis_increment(conn, tmp_path):
    g = make_tar(tmp_path, "Freemium_legi_global_20261108-140000.tar.gz", {
        P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml("LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"),
        P + CGI + "/article/x/LEGIARTI000000000002.xml": article_xml("LEGIARTI000000000002", "40", "VIGUEUR", "2020-01-01", "2999-01-01")})
    i = make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {
        P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml("LEGIARTI000000000001", "39", "MODIFIE", "2020-01-01", "2026-12-11"),
        "20261211-214211/liste_suppression_legi.dat": f"legi/x/{CGI}/article/x/LEGIARTI000000000002\n".encode()})
    res = appliquer_tout(conn, [i, g])
    assert [(r.fichier, r.statut, r.versions, r.suppressions) for r in res] == [
        (g.name, "appliquee", 2, 0), (i.name, "appliquee", 1, 1)]
    assert conn.execute("select etat from article_version where id='LEGIARTI000000000001'").fetchone()["etat"] == "MODIFIE"
    assert conn.execute("select count(*) n from article_version").fetchone()["n"] == 1

def test_rejouer_est_ignore(conn, tmp_path):
    g = make_tar(tmp_path, "Freemium_legi_global_20261108-140000.tar.gz", {})
    appliquer(conn, g)
    assert appliquer(conn, g).statut == "deja_appliquee"

def test_increment_anterieur_au_global_ignore(conn, tmp_path):
    appliquer(conn, make_tar(tmp_path, "Freemium_legi_global_20261108-140000.tar.gz", {}))
    assert appliquer(conn, make_tar(tmp_path, "LEGI_20261101-214211.tar.gz", {})).statut == "anterieure_au_global"

def test_increment_sans_global_refuse(conn, tmp_path):
    with pytest.raises(ArchiveHorsOrdre):
        appliquer(conn, make_tar(tmp_path, "LEGI_20261211-214211.tar.gz", {}))

def test_erreur_annule_tout(conn, tmp_path):
    g = make_tar(tmp_path, "Freemium_legi_global_20261108-140000.tar.gz", {
        P + CGI + "/article/x/LEGIARTI000000000001.xml": article_xml("LEGIARTI000000000001", "39", "VIGUEUR", "2020-01-01", "2999-01-01"),
        P + CGI + "/article/x/LEGIARTI000000000003.xml": b"<pas du xml"})
    with pytest.raises(ErreurLecture):
        appliquer(conn, g, lot=1)
    assert conn.execute("select count(*) n from article_version").fetchone()["n"] == 0
    assert not archive_appliquee(conn, g.name)
```

- [ ] **Step 2: Lancer** — `pytest indexer/tests/test_ingest.py -v` → FAIL.
- [ ] **Step 3: Implémenter** `ingest.py` et les commandes `load` et `sync`.
- [ ] **Step 4: Lancer** → PASS.
- [ ] **Step 5: Commit** — `indexer : application ordonnée et idempotente des archives`.

---

### Task 9: `indexer` — version applicable à une date, renvois, commande `article`

**Files:**
- Modify: `indexer/src/legi_index/repo.py`, `indexer/src/legi_index/cli.py`, `indexer/tests/conftest.py`
- Test: `indexer/tests/test_repo_read.py`, `indexer/tests/test_cli_article.py`

**Interfaces:**
- Consumes: fonctions d'écriture (Task 7), `legi_spider.numeros.num_key`, `legi_spider.textes.alias_to_id`, `legi_spider.textes.id_to_alias`.
- Produces:
  - `repo.version_a_date(conn, texte_id: str, num: str, d: date) -> ArticleVersion | None` : **règle de sélection** des Global Constraints (`num` passé par `num_key`) ; `liens` vide.
  - `repo.Renvoi` (dataclass) : `libelle: str`, `texte_id: str`, `num_key: str`, `version: ArticleVersion | None`.
  - `repo.renvois(conn, version_id: str, d: date) -> list[Renvoi]` : liens `CITATION` de la version ; cible = `(texte_id, num_key)` de `cible_version_id` si présente en base, sinon `(cible_texte_id, cible_num_key)` ; version de la cible à la date `d` ; sans doublon `(texte_id, num_key)` ; ordre d'apparition.
  - Fixtures dans `indexer/tests/conftest.py` : `art39` (charge `ART39` avec `num="39"` via `upsert_versions`) et `runner` (`typer.testing.CliRunner`, `DATABASE_URL` = `config.test_database_url()` via `monkeypatch`).
  - CLI `legi-index article TEXTE NUM [--date AAAA-MM-JJ] [--renvois]` (date par défaut : aujourd'hui, date locale). Sortie : `<alias> art. <num> — version <id> (<etat>, du <debut> au <fin>)`, le chemin, le texte, la nota si non vide, `https://www.legifrance.gouv.fr/codes/article_lc/<id>` ; avec `--renvois`, une ligne par renvoi (`→ <alias> art. <num> : <id>` ou `→ <libellé> : non trouvé à cette date`). Aucune version : `Aucune version de <alias> art. <num> applicable au <date>.`, code 1. Alias inconnu : liste des alias valides, code 2.
- Données de test (versions réelles de CGI art. 39) :

```python
ART39 = [  # (id, etat, debut, fin)
    ("LEGIARTI000006307556", "MODIFIE", "1981-07-01", "1982-09-02"),
    ("LEGIARTI000006307557", "MODIFIE", "1982-09-01", "1983-07-10"),
    ("LEGIARTI000006307581", "MODIFIE", "2003-12-31", "2004-03-27"),
    ("LEGIARTI000006307582", "MODIFIE", "2004-08-31", "2004-12-31"),
    ("LEGIARTI000027518420", "MODIFIE", "2013-06-07", "2014-01-01"),
    ("LEGIARTI000027654307", "MODIFIE_MORT_NE", "2014-01-01", "2013-12-30"),
    ("LEGIARTI000028434520", "MODIFIE", "2014-01-01", "2014-12-30"),
    ("LEGIARTI000046872552", "MODIFIE", "2023-01-01", "2024-01-01"),
    ("LEGIARTI000051213250", "MODIFIE", "2025-02-16", "2026-02-21"),
    ("LEGIARTI000053542680", "ABROGE_DIFF", "2026-02-21", "2027-01-01"),
    ("LEGIARTI000053154402", "VIGUEUR_DIFF", "2027-01-01", "2999-01-01"),
]
```

- [ ] **Step 1: Écrire les tests qui échouent**

```python
@pytest.mark.parametrize("d,attendu", [
    ("2023-06-01", "LEGIARTI000046872552"),
    ("1982-09-01", "LEGIARTI000006307557"),   # chevauchement : la plus récente
    ("2014-01-01", "LEGIARTI000028434520"),   # la mort-née est écartée
    ("2026-12-12", "LEGIARTI000053542680"),   # ABROGE_DIFF encore applicable
    ("2027-06-01", "LEGIARTI000053154402"),   # VIGUEUR_DIFF à venir
    ("2004-05-01", None),                     # trou : aucune version
    ("1900-01-01", None),
])
def test_version_a_date(conn, art39, d, attendu):
    v = version_a_date(conn, CGI, "39", date.fromisoformat(d))
    assert (v.id if v else None) == attendu

def test_saisie_libre_du_numero(conn):
    upsert_versions(conn, [parse_article(article_xml("LEGIARTI000000000064", "L64 A", "VIGUEUR", "2021-01-01", "2999-01-01", texte_id=LPF), "f.xml")])
    for saisie in ("L64 A", "L. 64 A", "l64a"):
        assert version_a_date(conn, LPF, saisie, date(2026, 1, 1)).id == "LEGIARTI000000000064"

def test_renvois_resolus_a_la_date(conn, art39):
    upsert_versions(conn, [
        parse_article(article_xml("LEGIARTI000000000219", "219", "MODIFIE", "2020-01-01", "2024-01-01"), "f.xml"),
        parse_article(article_xml("LEGIARTI000000000220", "219", "VIGUEUR", "2024-01-01", "2999-01-01"), "f.xml"),
        parse_article(article_xml("LEGIARTI000000000100", "209", "VIGUEUR", "2020-01-01", "2999-01-01",
            liens=(("CITATION", "", "", "CGI 219, 999 Z"), ("CITATION", "LEGIARTI000006307556", "", "CGI art. 39"))), "f.xml")])
    r = renvois(conn, "LEGIARTI000000000100", date(2023, 6, 1))
    assert [(x.num_key, x.version.id if x.version else None) for x in r] == [
        ("219", "LEGIARTI000000000219"), ("999z", None), ("39", "LEGIARTI000046872552")]

def test_cli_article_trouve(conn, art39, runner):
    r = runner.invoke(app, ["article", "cgi", "39", "--date", "2023-06-01"])
    assert r.exit_code == 0 and "LEGIARTI000046872552" in r.output
    assert "https://www.legifrance.gouv.fr/codes/article_lc/LEGIARTI000046872552" in r.output

def test_cli_article_trou(conn, art39, runner):
    r = runner.invoke(app, ["article", "CGI", "39", "--date", "2004-05-01"])
    assert r.exit_code == 1 and "Aucune version de CGI art. 39 applicable au 2004-05-01" in r.output

def test_cli_alias_inconnu(conn, runner):
    r = runner.invoke(app, ["article", "XYZ", "39"])
    assert r.exit_code == 2 and "CGIAN1" in r.output
```

- [ ] **Step 2: Lancer** — `pytest indexer/tests/test_repo_read.py indexer/tests/test_cli_article.py -v` → FAIL.
- [ ] **Step 3: Implémenter** `version_a_date` (une requête, `ORDER BY date_debut DESC, id DESC LIMIT 1`), `renvois` et la commande `article`.
- [ ] **Step 4: Lancer** → PASS ; puis `pytest spider indexer -v` → PASS.
- [ ] **Step 5: Commit** — `indexer : version applicable à une date, renvois et commande article`.

---

### Task 10: `indexer` — statistiques, échantillon, chargement réel

**Files:**
- Modify: `indexer/src/legi_index/repo.py`, `indexer/src/legi_index/cli.py`
- Create: `indexer/README.md`
- Test: `indexer/tests/test_stats_sample.py`

**Interfaces:**
- Consumes: `version_a_date`, `upsert_versions`, `legi_spider.textes.TEXTES`.
- Produces:
  - `repo.statistiques(conn) -> dict` : `{"versions": {alias: n}, "applicables_aujourdhui": {alias: n}, "citations": n, "citations_non_resolues": n, "archives": [fichier, ...]}` ; une citation est non résolue quand sa cible n'existe dans aucune version en base (sans tenir compte de la date).
  - `repo.echantillon(conn, n: int, graine: int = 0) -> list[dict]` : `n` couples (version tirée au hasard, date tirée au hasard dans `[date_debut, min(date_fin, aujourd'hui))`) ; versions mort-nées et versions dont cet intervalle est vide exclues ; seuls les tirages pour lesquels `version_a_date` renvoie bien la version tirée sont gardés ; chaque élément : `alias`, `num`, `date`, `version_id`, `url` (Légifrance) ; reproductible pour une graine donnée.
  - CLI `legi-index stats` et `legi-index sample [--n 50] [--graine 0] [--out echantillon.csv]` (CSV séparé par `;`, UTF-8 avec BOM, colonnes `alias;num;date;version_id;url;conforme`, `conforme` vide).

- [ ] **Step 1: Écrire les tests qui échouent**

```python
def test_statistiques(conn, art39):
    s = statistiques(conn)
    assert s["versions"]["CGI"] == len(ART39)
    assert s["applicables_aujourdhui"]["CGI"] == 1

def test_echantillon_reproductible_et_valide(conn, art39):
    a, b = echantillon(conn, 5, graine=1), echantillon(conn, 5, graine=1)
    assert a == b and len(a) == 5
    for e in a:
        assert e["version_id"] != "LEGIARTI000027654307"
        assert version_a_date(conn, CGI, e["num"], date.fromisoformat(e["date"])).id == e["version_id"]
```

- [ ] **Step 2: Lancer** — `pytest indexer/tests/test_stats_sample.py -v` → FAIL.
- [ ] **Step 3: Implémenter** `statistiques`, `echantillon`, les deux commandes, et `indexer/README.md` (installation, base Docker, `db init`, `sync`, `load`, `article`, `stats`, `sample`).
- [ ] **Step 4: Lancer** — `pytest spider indexer -v` → PASS.
- [ ] **Step 5: Chargement réel**

```powershell
legi-index db init
legi-index sync
legi-index stats
```
Expected : l'export complet puis chaque incrément `appliquee` ; `stats` affiche des versions et des articles applicables aujourd'hui pour les 6 textes. Noter la durée totale et la part de citations non résolues (point de départ de la phase 2, pas un critère d'échec).

- [ ] **Step 6: Contrôles sur les données réelles**

```powershell
legi-index article CGI 39 --date 2023-06-01      # → LEGIARTI000046872552
legi-index article CGI 39 --date 1982-09-01      # → LEGIARTI000006307557
legi-index article CGI 39 --date 2014-01-01      # → LEGIARTI000028434520
legi-index article CGI 39 --date 2004-05-01      # → Aucune version…, code 1
legi-index article CGI "1 A" --date 2026-12-12   # → LEGIARTI000006302199
legi-index article LPF "L64 A" --renvois          # → version en vigueur et ses renvois
```
Expected : les identifiants indiqués. Un écart signifie une erreur de lecture ou de sélection : corriger avant de continuer.

- [ ] **Step 7: Échantillon pour le critère de passage** — `legi-index sample --n 50 --out echantillon_phase1.csv`. Le porteur du projet ouvre chaque URL, compare texte et dates, remplit `conforme`. **Critère de passage de la phase 1 : 50 / 50 conformes.**
- [ ] **Step 8: Commit** — `indexer : statistiques, échantillon de contrôle et documentation` (sans `echantillon_phase1.csv` ni `data/`).

---

### Task 11: Images Docker et intégration continue

**Files:**
- Create: `spider/Dockerfile`, `indexer/Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`
- Modify: `deploy/docker-compose.yml`

**Interfaces:**
- Consumes: les deux composants et leurs commandes.
- Produces:
  - Image `legi-spider` : base `python:3.14-slim`, installe `spider/`, point d'entrée `legi-spider`.
  - Image `legi-index` : base `python:3.14-slim`, installe `spider/` puis `indexer/`, point d'entrée `legi-index`. Contexte de construction : la racine du dépôt.
  - Service compose `indexer` : image `legi-index`, `DATABASE_URL=postgresql://legi:legi@db:5432/legi`, volume `../data:/data`, `LEGI_DATA_DIR=/data/legi`, `depends_on: db`, aucun démarrage automatique (profil `jobs`) : lancé par `docker compose -f deploy/docker-compose.yml run --rm indexer sync` (commande à programmer chaque nuit sur l'hôte en phase 9).
  - CI `ci.yml` : à chaque push et pull request ; service PostgreSQL `pgvector/pgvector:pg17` (création de `legi_test`), Python 3.14, `pip install -e "./spider[dev]" -e "./indexer[dev]"`, `ruff check .`, `ruff format --check .`, `mypy spider/src indexer/src`, `pytest spider --cov=legi_spider --cov-fail-under=85`, `pytest indexer --cov=legi_index --cov-fail-under=85`, puis `docker build` des deux images.

- [ ] **Step 1: Écrire les Dockerfiles, `.dockerignore` (`.venv`, `data`, `.git`, caches) et le service `indexer`.**
- [ ] **Step 2: Construire et vérifier**

```powershell
docker compose -f deploy/docker-compose.yml --profile jobs build
docker compose -f deploy/docker-compose.yml run --rm indexer stats
docker run --rm legi-spider --help
```
Expected : construction sans erreur ; `stats` affiche les mêmes chiffres qu'à la Task 10 (même base) ; l'aide de `legi-spider` liste `download` et `parse`.

- [ ] **Step 3: Écrire `.github/workflows/ci.yml`** et vérifier sa syntaxe : `python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/ci.yml'))"` (installer `pyyaml` au besoin dans le venv) → aucune erreur. L'exécution réelle aura lieu au premier push.
- [ ] **Step 4: Commit** — `Images Docker des composants et intégration continue`.
