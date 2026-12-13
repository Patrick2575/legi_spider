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
