# Conception du « cerveau » d'un Agent IA Juridique pour experts-comptables

**Domaines :** fiscalité de l'entreprise et du dirigeant, droit commercial (v1), puis droit du travail (v2).

> **Version 3** : cible et périmètre arrêtés (experts-comptables, option « fiscalité + droit commercial » en v1). Les points encore ouverts sont regroupés en section 9.

## 1. Contexte et objectif du projet

L'objectif de ce projet est de concevoir l'architecture cognitive (« cerveau ») d'un agent IA destiné aux **experts-comptables**, pour les aider à conseiller leurs clients, chefs d'entreprise et dirigeants, sur :

1. **la fiscalité de l'entreprise et du dirigeant**, en particulier les dispositifs d'optimisation légaux (« niches fiscales »), leurs conditions et leurs limites ;
2. **le droit commercial et le droit des sociétés**, sur lequel reposent la plupart des montages (forme sociale, holding, transmission) ;
3. **le droit du travail** dans une seconde version (paie, conventions collectives, rupture du contrat).

Afin de garantir une fiabilité maximale, d'éviter l'invention de références légales (hallucinations) et de suivre l'évolution constante de la législation (une loi de finances par an au minimum), la solution repose sur une architecture **RAG agentique hybride**. Ce système combine une base de connaissances locale indexée (recherche vectorielle et par mots-clés exacts), alimentée par les jeux de données ouverts officiels, avec des interrogations ponctuelles des API publiques officielles.

### 1.1. Conclusion de l'étude de faisabilité

Le projet est **techniquement faisable** : toutes les briques existent et sont matures, et les volumes sont modestes (quelques dizaines de milliers d'articles pour les codes, versions comprises, et quelques milliers de documents de doctrine). Les risques principaux ne sont pas techniques :

| Risque | Nature | Réponse prévue |
| :--- | :--- | :--- |
| Application dans le temps des règles fiscales (année d'imposition, exercice, dispositifs expirés) | Juridique / données | Date de référence fiscale distincte de la date de version du texte (§ 2.2) |
| Recommandation d'un montage contestable | Juridique | Contrôle systématique de l'abus de droit et des conditions d'éligibilité (§ 2.5) |
| Articulation loi / doctrine administrative | Juridique | Règle d'articulation explicite, doctrine opposable identifiée (§ 2.1) |
| Portée et revirements de la jurisprudence | Juridique | Pondération multicritère et détection des revirements (§ 2.4) |
| Absence de jeu d'évaluation validé | Organisationnel | Jeu de référence construit avec un expert-comptable ou un fiscaliste dès le cadrage (§ 7) |

---

## 2. Exigences métier : les défis spécifiques au droit français

L'architecture technique doit impérativement répondre aux contraintes suivantes.

### 2.1. L'articulation des normes

#### En fiscalité (v1)

* La **loi** (Code général des impôts, Livre des procédures fiscales et leurs annexes) fixe la règle.
* La **doctrine administrative** publiée au **BOFiP** n'est pas une source de droit, mais elle est **opposable à l'administration** : le contribuable qui l'applique de bonne foi est protégé, même si elle est plus favorable que la loi (art. L80 A du LPF). Les **rescrits** publiés bénéficient d'une garantie comparable (art. L80 B du LPF).
* Le système doit distinguer, dans sa réponse, **ce que dit la loi** et **ce qu'admet l'administration**, et signaler tout écart entre les deux.
* La jurisprudence du Conseil d'État peut écarter une interprétation administrative ; la doctrine contraire à une décision récente doit être signalée.

#### En droit du travail (v2)

Le Code du travail ne suffit pas à lui seul. Le système doit articuler le Code du travail, la convention collective applicable (identifiée par son numéro **IDCC**) et, le cas échéant, les accords d'entreprise. **Il ne s'agit pas d'une pyramide fixe** : depuis les ordonnances de 2017, l'articulation entre accord de branche et accord d'entreprise dépend du thème traité.

| Bloc | Fondement | Règle | Exemples de thèmes |
| :--- | :--- | :--- | :--- |
| **Bloc 1** | art. L2253-1 | La convention de branche prime, sauf garanties au moins équivalentes dans l'accord d'entreprise | Salaires minima hiérarchiques, classifications, certains aspects de la durée du travail, période d'essai, CDD/intérim |
| **Bloc 2** | art. L2253-2 | La branche prime si elle le stipule expressément (clause de verrouillage) | Prévention des risques professionnels, handicap, primes pour travaux dangereux |
| **Bloc 3** | art. L2253-3 | **L'accord d'entreprise prime**, qu'il soit plus ou moins favorable | Tous les autres thèmes |

* La règle d'articulation est une **donnée métier par thème** (table thème → bloc), et non un classement statique des sources.
* Une convention collective ne s'impose à tous les employeurs de la branche que si elle a fait l'objet d'un **arrêté d'extension** ; ce statut est stocké en métadonnée.
* Les dispositions d'ordre public du Code du travail s'imposent dans tous les cas.

### 2.2. La validité temporelle

Un texte abrogé ou modifié fausse l'analyse. Le système doit appliquer **le droit applicable à la date de référence**, qui n'est pas forcément la date de la question.

* Chaque **version** d'un article est stockée comme une entrée distincte (identifiant de version `LEGIARTI…`), rattachée à l'article commun à toutes ses versions (identifiant `cid`).
* Métadonnées temporelles : `date_debut`, `date_fin` (convention LEGI : `2999-01-01` pour une version sans fin prévue) et `etat`, qui reprend les valeurs de la base LEGI : `VIGUEUR`, `VIGUEUR_DIFF` (entrée en vigueur différée), `MODIFIE`, `ABROGE`, `ABROGE_DIFF`, `TRANSFERE`, `ANNULE`, `PERIME`, `DISJOINT`, etc.
* **Spécificité fiscale :** la date d'entrée en vigueur d'une version ne coïncide pas toujours avec son application. Une loi de finances s'applique souvent « aux exercices clos à compter du… » ou « à l'impôt dû au titre de l'année… ». La date de référence d'une question fiscale est donc l'**exercice** ou l'**année d'imposition** concernés, et les dispositions transitoires de la loi modificative doivent être consultées.
* **Dispositifs à durée limitée :** de nombreux régimes de faveur ont une date de fin (investissements réalisés avant une date donnée, zones d'aménagement). Un dispositif expiré ne doit jamais être présenté comme disponible.
* La doctrine BOFiP est elle aussi datée : seule la version publiée à la date de référence est opposable.

### 2.3. La résolution des renvois croisés

Les textes renvoient fréquemment à d'autres textes (ex. : *« sous réserve des dispositions de l'article 219 »*, *« dans les conditions prévues à l'article L. 225-38 du code de commerce »*). Un découpage arbitraire par taille de texte détruit le contexte. Le système doit découper les textes **par article complet** et résoudre les références citées.

* **Source principale :** les liens déjà présents dans les fichiers XML de la base LEGI (balises `LIENS`).
* **Complément :** extraction par expression régulière, qui doit gérer les formes réelles : plages (*« articles 238 bis à 238 quater »*), indices latins (*bis, ter, quater…*), renvois relatifs (*« du présent chapitre »*, *« de l'article précédent »*), renvois vers les annexes du CGI ou vers un autre code.
* **Liens doctrine → loi :** chaque document BOFiP cite les articles du CGI qu'il commente ; ces liens sont extraits pour rattacher la doctrine aux articles.
* Un renvoi pointe vers un article (`cid`) ; il est résolu vers **la version applicable à la date de référence**.

### 2.4. La pondération de la jurisprudence

Toutes les décisions de justice n'ont pas la même portée. Le système hiérarchise les sources jurisprudentielles selon plusieurs critères.

**Juridiction administrative (fiscalité, v1) :**
1. **Juridiction :** Conseil d'État > cour administrative d'appel > tribunal administratif.
2. **Publication au Recueil Lebon :** publié au Recueil (A) > mentionné aux tables (B) > inédit (C).
3. **Formation :** Assemblée du contentieux et Section > plénière fiscale et chambres réunies > chambre jugeant seule.

**Juridiction judiciaire (droit commercial, droits d'enregistrement, et droit du travail en v2) :**
1. **Juridiction :** Cour de cassation > cour d'appel.
2. **Niveau de publication** (nomenclature de la Cour de cassation depuis 2021) : **B** (publié au Bulletin), **R** (commenté au Rapport annuel), **L** (Lettres de chambre), **C** (Communiqué), puis les décisions non publiées.
3. **Formation :** assemblée plénière et chambre mixte > formation de section > formation restreinte.

**Dans tous les cas :** un arrêt ancien peut avoir été abandonné par un revirement. La décision la plus récente de même rang prévaut ; les revirements identifiés doivent être signalés.

**Disponibilité des données :** les décisions des conseils de prud'hommes ne sont pas encore diffusées en open data et la couverture des tribunaux de commerce reste à vérifier. Elles sont **hors périmètre**.

### 2.5. Les limites de l'optimisation fiscale

Un expert-comptable engage sa responsabilité sur le conseil donné. Le système ne doit jamais présenter un dispositif d'optimisation sans ses limites.

* **Conditions d'éligibilité :** chaque dispositif est présenté avec toutes ses conditions (seuils, durées de détention, engagements, obligations déclaratives) et les cas de remise en cause.
* **Abus de droit :** tout montage est confronté à l'**abus de droit** (art. L64 du LPF : but exclusivement fiscal) et à l'abus de droit à but **principalement** fiscal (art. L64 A du LPF). Un montage sans substance économique doit être signalé comme risqué.
* **Sécurisation :** lorsque l'application d'un dispositif est incertaine, le système suggère le recours au **rescrit** (art. L80 B du LPF).
* **Obligations déclaratives :** les dispositifs transfrontières soumis à déclaration (directive « DAC 6 ») sont signalés.

---

## 3. Utilisateurs et périmètre fonctionnel

* **Utilisateurs cibles :** experts-comptables (et leurs collaborateurs) conseillant des TPE, PME et leurs dirigeants.
* **Positionnement :** outil d'aide à la décision **pour un professionnel**, qui reste seul responsable du conseil donné à son client. Les réponses s'adressent à un lecteur averti : terminologie technique, références précises, conditions et risques détaillés.
* **Périmètre fiscal de la v1** *(proposition, à confirmer)* :
  * impôt sur les sociétés et impôt sur le revenu professionnel (BIC, BNC), choix IR / IS ;
  * rémunération et revenus du dirigeant (salaire, dividendes, régime social associé lorsqu'il conditionne le choix) ;
  * régimes de groupe et de holding (régime mère-fille, intégration fiscale, apport-cession) ;
  * plus-values professionnelles et de cession de titres, dispositifs d'exonération ;
  * transmission d'entreprise (pacte Dutreil, droits d'enregistrement) ;
  * crédits et réductions d'impôt accessibles aux entreprises (ex. : crédit d'impôt recherche).
* **Hors périmètre v1 :** TVA, fiscalité locale, fiscalité internationale (hors signalement DAC 6), fiscalité patrimoniale des particuliers sans lien avec l'entreprise, droit du travail (v2), simulations chiffrées (envisagées ultérieurement sous forme d'outils de calcul déterministes, jamais de calcul par le LLM).

---

## 4. Choix technologiques et stack recommandée

| Brique technique | Option recommandée (contrôle & souveraineté) | Alternative managée / rapide | Justification métier |
| :--- | :--- | :--- | :--- |
| **Sources officielles (ingestion)** | **Exports XML de la DILA** (bases `LEGI`, `JADE`, `CASS`, `CAPP`, puis `KALI`, `ACCO`) + **BOFiP « publications en vigueur »** (data.gouv.fr) | API Légifrance (portail PISTE) | Gratuits (Licence Ouverte 2.0), **sans compte**. Les exports complets suivis de mises à jour incrémentales quotidiennes sont plus robustes que des appels API soumis à quotas. Le BOFiP publié ne contient que la doctrine en vigueur : l'historique est constitué par le système à partir du premier chargement. |
| **Sources officielles (temps réel, optionnel)** | **API Légifrance** + **API Judilibre** (via PISTE, compte requis) | Connecteurs MCP juridiques pré-construits | Vérification ponctuelle et jurisprudence la plus récente. Non nécessaire en v1. |
| **Base de recherche** | **PostgreSQL** (`pgvector` + recherche plein texte), **retenu** | Qdrant, Elasticsearch / OpenSearch | Recherche **hybride** nécessaire : les vecteurs capturent le sens (*« sortir de l'argent de la société sans trop d'impôt »*), la recherche lexicale cible les références exactes (`145`, `150-0 B ter`, `L64 A`). Les versions, liens et dates sont des données relationnelles : une seule base suffit pour ce volume. |
| **Embeddings & Reranking** | **BGE-M3** + **BGE-Reranker-v2-m3** (auto-hébergeables, exécutables sur la carte graphique locale) | Voyage Law / Cohere Rerank | BGE-M3 supporte le français et produit des vecteurs denses et creux (utile pour la partie lexicale). Le *reranker* réduit ~30 candidats aux 6 à 8 plus pertinents. |
| **Orchestration (le « cerveau »)** | **LangGraph** (Python) | LlamaIndex Workflows ou PydanticAI | Graphe d'états déterministe, étapes vérifiables, interruption native pour les questions de clarification. |
| **LLM (raisonnement)** | **Mistral Large** (API hébergée en UE) | Claude Sonnet / Opus ou Gemini Pro | Longue fenêtre de contexte, respect des consignes, sortie structurée. L'hébergement UE facilite la conformité RGPD et le secret professionnel. |
| **Évaluation** | **DeepEval** ou **Ragas** | Suite de tests maison (Pytest + LLM-as-a-Judge) | Mesure la fidélité aux sources (*faithfulness*) et détecte les hallucinations avant mise en production. |

**Données et outils existants à exploiter (v2, droit du travail) :** le **Code du travail numérique** (service public, code ouvert) fournit des données JSON des codes et conventions collectives et un service de recherche de l'IDCC à partir du SIRET d'une entreprise.

---

## 5. Structure de la solution : architecture à deux moteurs

Le système est découpé en deux moteurs indépendants : un **pipeline d'ingestion asynchrone** (alimentation et mise à jour de la base) et un **workflow agentique synchrone** (traitement des questions utilisateurs).

### 5.1. Moteur 1 : Pipeline d'ingestion et d'indexation (base locale)

* **Périmètre documentaire, par ordre de priorité :**
  * **v1 : fiscalité et droit commercial**
    1. Code général des impôts (`LEGITEXT000006069577`) et ses annexes.
    2. Livre des procédures fiscales (`LEGITEXT000006069583`).
    3. Doctrine administrative : **BOFiP-Impôts**, séries correspondant au périmètre du § 3, y compris les rescrits publiés.
    4. Code de commerce (`LEGITEXT000005634379`), en priorité le droit des sociétés.
    5. Code civil (`LEGITEXT000006070721`), droit des contrats et des sociétés (art. 1100 et suivants, art. 1832 et suivants).
    6. Jurisprudence fiscale du Conseil d'État et des cours administratives d'appel (base `JADE`), puis Cour de cassation, chambre commerciale (base `CASS`).
  * **v2 : droit du travail**
    7. Code du travail (`LEGITEXT000006072050`), parties législative et réglementaire.
    8. Conventions collectives (`KALI`) : sélection initiale des conventions couvrant le plus de salariés (≈ 30), textes de base, avenants et arrêtés d'extension.
    9. Accords d'entreprise publics (`ACCO`) ; possibilité de charger l'accord propre à un client.
    10. Cour de cassation, chambre sociale (`Judilibre`).
* **Stratégie de découpage (*chunking*) structurel :**
  * Unité de base : **1 *chunk* = 1 version d'article complète** (ou 1 alinéa pour les articles très longs, en conservant le rattachement à l'article).
  * Enrichissement contextuel : inclusion systématique du chemin hiérarchique (Livre, Partie, Titre, Chapitre, Section) dans le texte vectorisé.
  * BOFiP : 1 *chunk* = 1 paragraphe numéroté (les paragraphes du BOFiP sont numérotés et cités ainsi : *BOI-IS-BASE-10-10 § 50*).
  * Jurisprudence : découpage selon les zones structurées de la décision (sommaire / analyse, motifs, dispositif).
* **Schéma de métadonnées obligatoires :**
  * `source` (`LEGI`, `BOFIP`, `JADE`, `JURI`, puis `KALI`, `ACCO`)
  * `code` ou `texte` (ex. : Code général des impôts, BOI-IS-BASE-10-10)
  * `id_version` (ex. : `LEGIARTI…`) et `cid` (identifiant commun aux versions)
  * `numero_article` (forme normalisée, ex. : `150-0 B ter`, `L64 A`, `L1232-1`)
  * `chemin_hierarchique`
  * `date_debut`, `date_fin`, `etat` (valeurs § 2.2)
  * `articles_cites` (liste de `cid`, issue des liens LEGI, des références BOFiP et de l'extraction complémentaire)
  * BOFiP : `identifiant_boi`, `numero_paragraphe`, `date_publication`, `serie`
  * Jurisprudence : `juridiction`, `chambre` ou `formation`, `niveau_publication` (Lebon A/B/C ou B/R/L/C), `date_decision`, `numero` (requête ou pourvoi), `solution`
  * v2 : `idcc`, `etendu` (oui/non), `date_extension`
* **Synchronisation continue :**
  * Chargement initial à partir des exports complets.
  * Tâche planifiée quotidienne (job nocturne) intégrant les fichiers incrémentaux de la DILA et les mises à jour du BOFiP (avec conservation datée des paragraphes modifiés).
  * Contrôle de cohérence après chaque mise à jour (nombre d'articles en vigueur, renvois non résolus).
  * Vigilance particulière en fin et début d'année (publication de la loi de finances et des commentaires BOFiP associés).

### 5.2. Moteur 2 : Workflow agentique de traitement d'une question

Le traitement d'une requête utilisateur suit un graphe d'états strict en **5 étapes séquentielles**.

#### Étape 1 : Qualification et routage
* **Domaine :** identifier le domaine (**fiscal**, **commercial** ou **mixte** ; **travail** en v2) afin de cibler le bon corpus.
* **Extraction des faits :** isoler les variables clés :
  * date de référence (exercice, année d'imposition, date de l'opération) ;
  * forme juridique et régime d'imposition (IR / IS) ;
  * taille de l'entreprise (chiffre d'affaires, effectif, total de bilan), qui conditionne de nombreux dispositifs ;
  * statut et situation du dirigeant (mandataire social, associé, détention du capital) ;
  * nature de l'opération envisagée (cession, transmission, restructuration, rémunération) ;
  * v2 : convention collective / IDCC, thème au sens des blocs du § 2.1.
* **Gestion des informations manquantes :** si une donnée bloquante fait défaut (ex. : régime d'imposition inconnu, exercice non précisé), le workflow s'interrompt pour poser une question de clarification au lieu de formuler des hypothèses.

#### Étape 2 : Réécriture et recherche hybride
* **Accès direct par référence :** les références explicites présentes dans la question (ex. : « article 150-0 B ter », « BOI-IS-BASE-10-10 ») sont détectées et le texte est récupéré directement, sans passer par la recherche.
* **Traduction juridique :** reformulation de la question en terminologie technique (ex. : *« vendre ma boîte en payant moins d'impôt »* → *« plus-value de cession de titres, abattement, apport-cession art. 150-0 B ter, report d'imposition »*).
* **Interrogation parallèle :** recherche hybride (vecteurs + lexicale) sur la base locale (loi, doctrine, jurisprudence) et, si nécessaire, appel en temps réel aux API officielles pour les décisions les plus récentes.

#### Étape 3 : Résolution des renvois et filtrage temporel
* **Expansion du contexte :** récupération des articles cités (`articles_cites`), profondeur de 1 niveau, dans leur version applicable à la date de référence ; rattachement des paragraphes BOFiP commentant les articles retenus.
* **Contrôle temporel :** exclusion de tout texte non applicable à la date de référence (y compris les dispositifs expirés), ou marquage explicite comme disposition historique si pertinent.

#### Étape 4 : Reranking et articulation des normes
* **Filtrage sémantique :** passage des ~30 extraits candidats dans le modèle de *reranking* pour ne conserver que les 6 à 8 sources les plus pertinentes, en garantissant la présence d'au moins un texte de loi lorsque la doctrine est retenue.
* **Articulation des normes :** distinction loi / doctrine opposable (§ 2.1) ; en v2, application de la règle du bloc correspondant au thème.
* **Pondération de la jurisprudence :** application des critères du § 2.4.

#### Étape 5 : Génération, contrôle des risques et vérification anti-hallucination
* **Rédaction structurée :** réponse organisée en :
  1. principe légal applicable ;
  2. position de l'administration (BOFiP) et écarts éventuels avec la loi ;
  3. conditions d'éligibilité et cas de remise en cause ;
  4. éclairage jurisprudentiel ;
  5. **risques** : abus de droit (L64, L64 A), obligations déclaratives, opportunité d'un rescrit.
* **Citations par identifiant :** le LLM cite les sources **par leur identifiant** dans le contexte validé à l'étape 4 ; les références affichées (numéro d'article, paragraphe BOFiP, numéro de décision) sont reconstituées à partir de ces identifiants. Un numéro inventé est ainsi impossible.
* **Vérification de fidélité :** contrôle, phrase par phrase, que chaque affirmation est bien soutenue par la source citée (un article correct peut être cité à l'appui d'une affirmation fausse). Le passage non soutenu est corrigé ou retiré avant affichage.
* **Mention de la date d'application :** la réponse indique la date de référence retenue et la date de mise à jour de la base.

---

## 6. Exigences non fonctionnelles

* **Fraîcheur des données :** base mise à jour au plus tard J+1 après publication officielle.
* **Traçabilité :** chaque réponse est journalisée avec la question, la date de référence, l'heure, la réponse et, pour chaque source utilisée, son identifiant **et le texte exact remis au modèle**. Le journal suffit seul à montrer ce que le moteur avait sous les yeux, quelles que soient les évolutions ultérieures de la base, afin que l'expert-comptable puisse justifier son conseil.
* **Conservation des versions :** une version retirée par la DILA (liste de suppression des incréments) n'est pas effacée : elle est marquée supprimée (date et archive), n'est plus jamais proposée comme applicable, et reste consultable par son identifiant.
* **Confidentialité :** les questions contiennent des informations couvertes par le secret professionnel de l'expert-comptable (situation financière des clients, données personnelles des dirigeants) ; hébergement et traitements dans l'UE, aucune réutilisation des données pour l'entraînement de modèles, durée de conservation à définir.
* **Environnement de développement :** exécution locale (PostgreSQL, modèles d'embeddings et de reranking sur la carte graphique locale).
* **Latence cible, volumétrie et budget :** *à définir* (voir § 9).

---

## 7. Évaluation et critères d'acceptation

L'évaluation est le principal risque du projet : sans jeu de référence validé par un professionnel, la qualité ne peut pas être mesurée.

* **Jeu de référence :** au moins 50 questions en phase de cadrage, puis 200, rédigées ou validées par un expert-comptable ou un fiscaliste, avec pour chacune la réponse attendue, les sources attendues et la date de référence. Il doit inclure des cas pièges :
  * dispositif expiré ou modifié par la dernière loi de finances ;
  * écart entre la loi et la doctrine BOFiP ;
  * montage relevant de l'abus de droit ;
  * condition d'éligibilité non remplie (seuil, durée de détention) ;
  * revirement de jurisprudence ;
  * information bloquante manquante.
* **Critères d'acceptation (cibles à confirmer) :**
  * 0 % de référence inexistante dans les réponses.
  * 0 % de dispositif expiré présenté comme applicable.
  * ≥ 90 % de fidélité aux sources (*faithfulness*).
  * ≥ 85 % de rappel sur les sources attendues.
  * 100 % des montages à risque accompagnés d'un signalement de l'abus de droit.
  * 100 % des questions comportant une information bloquante manquante aboutissent à une question de clarification et non à une hypothèse.
* **Non-régression :** le jeu de référence est rejoué à chaque modification du pipeline ou du modèle, et après chaque loi de finances.

---

## 8. Cadre réglementaire

* **Consultation juridique :** l'expert-comptable est autorisé à donner des consultations juridiques et fiscales dans le cadre de sa mission (loi n° 71-1130 du 31 décembre 1971, art. 59 ; ordonnance n° 45-2138 du 19 septembre 1945, art. 22). L'agent est un **outil d'aide au professionnel** : il ne s'adresse pas directement aux clients finaux, et la responsabilité du conseil reste celle de l'expert-comptable. Un avertissement en ce sens figure dans l'interface.
* **Secret professionnel et RGPD :** base légale du traitement, information des utilisateurs, minimisation, durée de conservation des questions, sous-traitance (fournisseur du LLM) encadrée contractuellement.
* **Licences :** données publiées sous Licence Ouverte 2.0 (mention de la source et de la date de mise à jour).

---

## 9. Points ouverts

| # | Question | Impact | Statut |
| :--- | :--- | :--- | :--- |
| 1 | Utilisateurs cibles | Ton, clarifications, cadre réglementaire | **Tranché** : experts-comptables |
| 2 | Positionnement | Avertissements, responsabilité | **Tranché** : outil d'aide au professionnel |
| 3 | Périmètre fiscal exact de la v1 (proposition au § 3) | Corpus, jeu de référence | À confirmer |
| 4 | Qui construit et valide le jeu de référence (expert-comptable ou fiscaliste disponible) ? | Faisabilité de l'évaluation (§ 7) | Ouvert |
| 5 | Choix définitif de la base (PostgreSQL seul ou PostgreSQL + moteur vectoriel dédié) | Architecture | **Tranché** : PostgreSQL seul (`pgvector`), exécuté sous Docker ; recherche isolée derrière une interface pour pouvoir brancher un moteur dédié si les mesures l'exigent |
| 6 | Hébergement des modèles en production (BGE-M3, reranker) | Coûts, latence | Développement : carte graphique locale ; production ouverte |
| 7 | Interface utilisateur (API, chat web, intégration dans un logiciel de cabinet) | Périmètre de développement | **Architecture tranchée** : serveur API public + client web (phase 4) ; intégration à un logiciel de cabinet à étudier plus tard |
| 8 | Volumétrie, latence cible et budget mensuel | Dimensionnement | Ouvert |
| 9 | Journal des réponses : durée de conservation et droits d'accès (il contient des informations sur les clients, couvertes par le secret professionnel et le RGPD) | Conformité, stockage | **Principe tranché** : journal avec copie des textes utilisés ; durée et accès à fixer en phase 4 |
