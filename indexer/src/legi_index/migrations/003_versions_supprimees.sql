-- Les versions retirées par la DILA (liste de suppression des incréments) sont conservées :
-- marquées avec l'horodatage et le nom de l'archive, jamais proposées comme applicables,
-- consultables par identifiant. Une version republiée redevient active.
ALTER TABLE article_version ADD COLUMN supprime_le timestamp, ADD COLUMN supprime_par text;
