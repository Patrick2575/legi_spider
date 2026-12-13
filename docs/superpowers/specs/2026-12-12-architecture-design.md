# Conception — Architecture de l'agent juridique et fiscal pour experts-comptables

**Date :** 2026-12-12 (révisée : découpage en composants, partie publique, déploiement)
**Référence métier :** [cahier_des_charges.md](../../../cahier_des_charges.md) (version 3). Ce document en reprend les décisions techniques ; il ne répète pas les exigences métier.

## 1. Intention

Donner aux experts-comptables un assistant qui répond aux questions de fiscalité de l'entreprise et du dirigeant, et de droit des sociétés, **avec des sources exactes, datées et vérifiables**, pour qu'ils puissent conseiller leurs clients (dispositifs d'optimisation légaux, conditions, risques) en restant seuls responsables du conseil.

L'outil de lecture des données officielles (`spider`) est aussi un **produit en soi**, réutilisable en dehors de l'agent.

## 2. Objectifs, non-objectifs, anti-objectifs

* **Objectifs v1 :** fiscalité de l'entreprise et du dirigeant (périmètre § 3 du cahier) + droit des sociétés et des contrats ; réponse structurée en 5 parties avec citations ; données à jour à J+1 ; accès par une application web.
* **Non-objectifs v1 :** droit du travail (v2), TVA, fiscalité locale et internationale, simulations chiffrées.
* **Anti-objectifs (échec même si « ça marche ») :**
  * citer un article, un paragraphe BOFiP ou une décision qui n'existe pas ;
  * présenter un dispositif expiré ou une version abrogée comme applicable ;
  * recommander un montage sans signaler le risque d'abus de droit ;
  * répondre par hypothèse quand une information bloquante manque ;
  * lier le lecteur de données officielles à notre base ou à notre agent (il doit rester réutilisable).

## 3. Contraintes

* Développement sur un poste Windows 11 : GPU GeForce GTX 1660 SUPER (6 Go, pilote 621.47), Docker Desktop 29.10 (WSL 2), Python 3.14, ~550 Go libres sur `D:`.
* Données publiques sous Licence Ouverte 2.0 (DILA, DGFiP), téléchargeables **sans compte**.
* Questions couvertes par le secret professionnel : LLM hébergé dans l'UE, sans réutilisation des données ; hébergement de production dans l'UE.

## 4. Approches envisagées

### 4.1. Stockage et recherche

| Option | Avantages | Inconvénients |
| :--- | :--- | :--- |
| **A. PostgreSQL seul** (`pgvector` dense + `sparsevec`, plein texte) | Une seule base : versions, liens, filtres de date et vecteurs dans une même requête ; un service à opérer ; volume (100–200 k *chunks*) très en dessous des limites | Classement plein texte moins fin que BM25 (compensé par les vecteurs creux de BGE-M3) |
| B. PostgreSQL + Qdrant | Recherche hybride native de meilleure qualité | Deux systèmes à synchroniser à chaque mise à jour nocturne |
| C. Elasticsearch / OpenSearch | BM25 natif | Mal adapté aux versions et aux liens ; lourd en local |

**Retenu : A.** La recherche est isolée derrière une interface pour pouvoir brancher B si les mesures l'exigent.

### 4.2. Découpage du logiciel

| Option | Avantages | Inconvénients |
| :--- | :--- | :--- |
| Monolithe modulaire (un paquet) | Le plus simple tant que le schéma évolue | Tout se déploie ensemble ; frontières tenues par la seule discipline ; lecteur de données non réutilisable seul |
| **Composants autonomes dans un même dépôt** | Chaque composant se teste, se versionne et se déploie seul ; frontières imposées par la structure ; contrats explicites | Un peu plus de configuration (un `pyproject.toml` et une image par composant) |
| Microservices complets | Isolation maximale | Appels réseau, versions d'API et supervision multipliés, pour un seul développeur et une seule machine |

**Retenu : composants autonomes dans un même dépôt**, choisi par le porteur du projet. Seuls les composants qui en ont besoin exposent une API réseau (service de vecteurs, serveur public).

### 4.3. Langage du lecteur de données

Mesure du 2026-12-12 sur l'incrément réel `LEGI_20261211-214211.tar.gz`, en Python 3.14 sans bibliothèque optimisée : lecture en flux de l'archive et analyse de 4 339 articles (93 Mo de XML) en **2,5 s** (≈ 1 700 articles/s, 37 Mo/s). Estimation pour l'export complet : 1 à 2 min pour le périmètre v1, 5 à 10 min pour tout LEGI. L'analyse XML s'exécute déjà en code compilé ; le goulot sera l'écriture en base.

**Retenu : Python.** Un cœur en Rust appelable depuis Python (PyO3) reste possible sans changer l'interface, si une mesure le justifie (traitement de tous les fonds de la DILA avec des analyses lourdes).

## 5. Décisions techniques

### 5.1. Environnement
* PostgreSQL 17 + `pgvector`, via Docker (image `pgvector/pgvector:pg17`), volume persistant.
* Python 3.14 ; en développement, un environnement virtuel unique à la racine (`py -3.14 -m venv .venv`) dans lequel chaque composant est installé en mode éditable ; chaque composant a son propre `pyproject.toml`.
* Modèles : BGE-M3 et BGE-Reranker-v2-m3 en demi-précision (fp16) sur le GPU.
* LLM : Mistral Large via API (UE), derrière une interface pour permettre un autre fournisseur.
* **Aucun compte requis** pour les sources de la v1 ; le portail PISTE (API Légifrance et Judilibre) est optionnel.

### 5.2. Composants et contrats

```
spider/       legi-spider : archives DILA → enregistrements (bibliothèque + CLI JSON Lines), sans base
indexer/      legi-index  : propriétaire du schéma ; enregistrements → PostgreSQL ; synchronisation ; vecteurs
embeddings/   service interne : texte → vecteurs, reranking (GPU)
agent/        legi-agent  : bibliothèque, graphe LangGraph en 5 étapes
server/       API HTTP publique : comptes, conversations, réponses en flux, sources, traçabilité
client/       application web de l'expert-comptable
deploy/       docker-compose.yml, configuration du proxy
```

| Composant | Rôle | Langage | Dépend de | Phase |
| :--- | :--- | :--- | :--- | :--- |
| **spider** | Télécharge et lit les archives DILA ; produit des enregistrements neutres (versions d'articles, liens, suppressions). Aucune dépendance à une base | Python | — | 1 |
| **indexer** | Seul propriétaire du schéma PostgreSQL (migrations) ; charge les enregistrements ; synchronisation nocturne ; à partir de la phase 2, découpage et vecteurs | Python | spider (bibliothèque), PostgreSQL, embeddings | 1 |
| **embeddings** | Service HTTP interne : vecteurs denses et creux, reranking ; seul détenteur du modèle | Python, GPU | — | 2 |
| **agent** | Bibliothèque de raisonnement : les 5 étapes du cahier § 5.2 ; lit la base | Python | PostgreSQL, embeddings, LLM | 3 |
| **server** | API publique : authentification, conversations, réponses en flux, questions de clarification, sources, historique, journal de traçabilité, quotas | Python (FastAPI) | agent | 4 |
| **client** | Application web : conversation, date de référence, panneau des sources avec liens Légifrance / BOFiP, réponses aux questions de clarification, copie ou export de la réponse | TypeScript | server | 4 |

**Contrats entre composants :**

| Entre | Contrat |
| :--- | :--- |
| spider → indexer | API Python `lire_archive()` et format JSON Lines documenté, avec numéro de version du format |
| indexer ↔ agent | Schéma PostgreSQL ; migrations uniquement dans `indexer` ; l'agent se connecte avec un rôle en **lecture seule** |
| indexer, agent → embeddings | API HTTP interne (`POST /embed`, `POST /rerank`) ; chaque réponse indique le nom et la version du modèle ; l'agent refuse un modèle différent de celui qui a servi à indexer |
| client → server | API HTTP publique décrite en OpenAPI ; réponses en flux (Server-Sent Events) |

**Pourquoi séparer agent et server :** l'agent reste une logique de raisonnement testable sans réseau ; le serveur porte les préoccupations publiques (comptes, quotas, journalisation, RGPD) qui n'ont rien à faire dans le raisonnement.

### 5.3. Modèle de données (cœur)
* `texte` : un code ou un document (ex. `LEGITEXT000006069577`, CGI), avec un alias court (`CGI`, `LPF`…).
* `article_version` : identifiant de version (`LEGIARTI…`), texte de rattachement, numéro tel que publié et numéro normalisé (`num_key`), contenu, nota, chemin hiérarchique, `date_debut`, `date_fin`, `etat`.
* Un **article** est identifié par `(texte_id, num_key)`. Constat sur les données réelles : les fichiers LEGI ne portent pas d'identifiant commun aux versions d'un article (chaque version a son `LEGIARTI`, et la liste `VERSIONS` évolue quand des versions anciennes sont ajoutées) ; le numéro dans le texte est la clé stable et c'est celle qu'utilise un professionnel (« article 39 du CGI »).
* `lien` : version source → cible (version `LEGIARTI`, ou couple texte + numéro pour les citations sans identifiant), type de lien, libellé d'origine.
* `chunk` (phase 2) : texte indexé, rattaché à une version, un paragraphe BOFiP ou une zone de décision ; vecteur dense, vecteur creux, index plein texte.
* `sync_etat` : archives appliquées, par source.
* **Versions supprimées par la DILA :** conservées, avec `supprime_le` (horodatage de l'archive) et `supprime_par` (nom de l'archive) ; exclues de toute sélection à une date et de toute résolution de renvoi ; consultables par identifiant. Une version republiée plus tard redevient active.
* `journal_reponse` (phases 3–4) : question, date de référence, heure, réponse, et pour chaque source citée son identifiant et le texte exact remis au modèle. Le journal est une preuve autonome : il ne dépend pas de l'état ultérieur de la base. Écrit par le serveur à partir de la trace produite par l'agent.
  * *Approche écartée :* historiser toute la base (chaque modification d'une version conservée avec sa période de connaissance) et ne stocker que des identifiants dans le journal. Elle répond à « que savait la base ? » au prix d'un second filtre de dates dans toutes les requêtes ; la question juridique est « qu'a vu le moteur ? », à laquelle la copie dans le journal répond directement.

Requête temporelle de base : `date_debut <= :date_ref AND :date_ref < date_fin`, versions `MODIFIE_MORT_NE` et `ANNULE` exclues ; en cas de chevauchement, la version la plus récente l'emporte.

### 5.4. Sources (sans compte) et ingestion

Sources vérifiées le 2026-12-12, toutes en téléchargement libre :

| Source | Emplacement | Contenu | Mise à jour |
| :--- | :--- | :--- | :--- |
| LEGI | `echanges.dila.gouv.fr/OPENDATA/LEGI/` | Tous les codes, dont CGI, LPF, Code de commerce, Code civil | Export complet (`Freemium_legi_global_*.tar.gz`, 1,2 Go) + fichier incrémental quotidien (`LEGI_AAAAMMJJ-*.tar.gz`) |
| JADE | `echanges.dila.gouv.fr/OPENDATA/JADE/` | Conseil d'État, CAA, TA | Export complet + incréments quotidiens |
| CASS | `echanges.dila.gouv.fr/OPENDATA/CASS/` | Cour de cassation | Export complet + incréments |
| CAPP | `echanges.dila.gouv.fr/OPENDATA/CAPP/` | Cours d'appel | Export complet seul |
| BOFiP | data.gouv.fr, jeu « BOFiP Impôts - publications en vigueur » | Doctrine fiscale en vigueur | À vérifier en phase 5 |
| KALI, ACCO | `echanges.dila.gouv.fr/OPENDATA/` | Conventions et accords | v2 |

* **LEGI :** chargement initial depuis l'export complet, lu en flux (archive non décompressée sur disque), en ne retenant que les dossiers des textes du périmètre. Puis intégration quotidienne des fichiers incrémentaux, dans l'ordre, avec reprise sur `sync_etat`. Chaque incrément contient `liste_suppression_legi.dat` (versions à supprimer).
* **Citations entre articles du CGI :** dans les fichiers LEGI, elles n'ont pas d'identifiant ; elles prennent la forme d'un libellé (`CGI 39 A, 39 B, 273`, `CGIAN1 38 A`, `CGI Livre des procédures fiscales L36`) qui doit être découpé.
* **Limite du BOFiP :** le jeu publié ne contient que la doctrine **en vigueur**, sans historique. L'ingestion conserve une copie datée de chaque paragraphe dès le premier chargement et en détecte les changements jour après jour. Pour les dates antérieures, la réponse le signale.
* **Jurisprudence judiciaire :** les exports CASS et CAPP de la DILA remplacent l'API Judilibre pour la v1.

### 5.5. Déploiement
* **Une image Docker par composant** (spider, indexer, embeddings, server) ; le client est compilé en fichiers statiques servis par le proxy.
* **Un fichier `deploy/docker-compose.yml`**, le même en développement et sur un serveur de production unique (hébergeur dans l'UE) :
  * `db` : PostgreSQL + pgvector, volume persistant ;
  * `indexer` : tâche lancée chaque nuit (`legi-index sync` : téléchargement, lecture, chargement), par le planificateur de l'hôte ou un conteneur planificateur ;
  * `embeddings` : service GPU (phase 2) ;
  * `server` : API publique, embarque la bibliothèque `agent` (phase 4) ;
  * `proxy` : HTTPS, sert le client, route `/api` vers `server` (phase 4).
* **Intégration continue (GitHub Actions)** : tests de chaque composant (avec un PostgreSQL de service), construction des images.
* Secrets (clé du LLM, mots de passe) dans un fichier `.env` jamais commité.
* GPU sous Docker en développement : Docker Desktop (WSL 2) permet `gpus: all` ; à vérifier en phase 2, repli possible sur l'exécution du service de vecteurs directement sous Windows.

### 5.6. Point de départ
**Phase 1 : CGI, annexes et LPF dans PostgreSQL, sans IA**, réalisée par `spider` et `indexer`. Livrable : une commande qui renvoie un article dans sa version applicable à une date donnée, avec ses dates, son état et ses renvois. Critère de sortie : un échantillon de 50 articles et dates contrôlé contre Légifrance, 100 % conforme.

## 6. Plan par phases

| Phase | Contenu | Critère de passage |
| :--- | :--- | :--- |
| 0. Cadrage et environnement | Docker + PostgreSQL/pgvector, environnement Python ; jeu de 50 questions avec un expert-comptable ou fiscaliste ; périmètre fiscal confirmé | Base opérationnelle ; 50 questions validées |
| 1. Socle légal | `spider` et `indexer` : CGI, annexes et LPF, versions, liens ; images Docker, intégration continue | Échantillon conforme à Légifrance à 100 % |
| 2. Recherche hybride | Service `embeddings`, découpage, vecteurs (dense + creux), plein texte, fusion, filtre de date, accès direct par référence | Rappel des sources attendues mesuré sur le jeu |
| 3. Agent minimal | Bibliothèque `agent` : 5 étapes, citations par identifiant, vérification de fidélité ; commande de test | 0 référence inventée ; première mesure de fidélité |
| 4. Serveur et client | `server` (API, comptes, conversations, flux) et `client` web minimal, pour que le professionnel teste l'outil | Le professionnel pose les questions du jeu depuis le navigateur |
| 5. Doctrine | BOFiP (paragraphes, liens vers le CGI, historique constitué), articulation loi / doctrine, reranker | Écarts loi / doctrine signalés sur les cas pièges |
| 6. Droit des sociétés | Code de commerce, Code civil ; questions mixtes | Questions mixtes du jeu traitées |
| 7. Jurisprudence | Conseil d'État (JADE), Cour de cassation chambre commerciale (CASS) ; pondération, revirements | Revirements signalés sur les cas pièges |
| 8. Garde-fous | Abus de droit, dispositifs expirés, rescrit, DAC 6 ; jeu porté à 200 questions | Critères d'acceptation du cahier § 7 atteints |
| 9. Exploitation | Synchronisation nocturne planifiée et surveillée, sauvegardes, HTTPS, mise en production | Mise à jour J+1 automatique et surveillée |
| v2. Droit du travail | Code du travail, KALI, ACCO, chambre sociale ; 3 blocs, IDCC | À définir |

## 7. Laissé au développeur
* Choix des bibliothèques de lecture XML et d'accès à PostgreSQL (le plan de la phase 1 en fixe pour cette phase).
* Paramètres des index vectoriels et poids de la fusion (à régler sur le jeu de référence).
* Cadre de l'application web (à choisir en phase 4).

## 8. Points ouverts (repris du cahier § 9)
Périmètre fiscal exact, disponibilité d'un professionnel pour le jeu de référence, hébergement en production, forme exacte du client (application web seule ou intégration au logiciel du cabinet), volumétrie et budget, durée de conservation et droits d'accès du journal des réponses.
