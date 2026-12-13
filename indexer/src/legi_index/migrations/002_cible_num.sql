-- Le numéro cité est gardé tel qu'écrit (« 170 1 ») : la résolution compare mot à mot avec les
-- numéros d'articles, pour que le § 1 de l'art. 170 ne devienne pas l'art. 1701.
-- Les liens chargés avant cette migration portent l'ancienne clé : recharger les archives.
ALTER TABLE lien RENAME COLUMN cible_num_key TO cible_num;
