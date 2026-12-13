"""Fabrique de fichiers XML et d'archives au format LEGI, pour les tests (spider et indexer)."""

import io
import tarfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

CGI = "LEGITEXT000006069577"
LPF = "LEGITEXT000006069583"
P = "20261211-214211/legi/global/code_et_TNC_en_vigueur/code_en_vigueur/LEGI/TEXT/00/00/06/06/95/"


def article_xml(
    id: str,
    num: str,
    etat: str,
    debut: str,
    fin: str,
    *,
    texte_id: str = CGI,
    chemin: tuple[str, ...] = ("Livre premier", "Chapitre premier"),
    contenu: str = "<p>Texte.</p>",
    nota: str = "",
    liens: tuple[tuple[str, str, str, str], ...] = (),
) -> bytes:
    """XML d'une version d'article, de même structure que les fichiers LEGI réels."""
    num_xml = f"<NUM>{escape(num)}</NUM>" if num else ""
    tm = "".join(
        f'<TM><TITRE_TM debut="1950-01-01" fin="2999-01-01" id="LEGISCTA{i:012d}">{escape(t)}</TITRE_TM>'
        for i, t in enumerate(chemin)
    ) + "</TM>" * len(chemin)
    liens_xml = "".join(
        f'<LIEN cidtexte={quoteattr(cid)} datesignatexte="" id={quoteattr(lid)} naturetexte="" nortexte="" '
        f'num="" numtexte="" sens="source" typelien={quoteattr(typ)}>{escape(lib)}</LIEN>'
        for typ, lid, cid, lib in liens
    )
    nota_xml = f"<CONTENU>{nota}</CONTENU>" if nota else "<CONTENU/>"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<ARTICLE>
<META>
<META_COMMUN>
<ID>{id}</ID>
<ORIGINE>LEGI</ORIGINE>
<NATURE>Article</NATURE>
</META_COMMUN>
<META_SPEC>
<META_ARTICLE>
{num_xml}
<ETAT>{etat}</ETAT>
<DATE_DEBUT>{debut}</DATE_DEBUT>
<DATE_FIN>{fin}</DATE_FIN>
<TYPE>AUTONOME</TYPE>
</META_ARTICLE>
</META_SPEC>
</META>
<CONTEXTE>
<TEXTE cid="{texte_id}" nature="CODE">
<TITRE_TXT id_txt="{texte_id}">Titre</TITRE_TXT>
{tm}
</TEXTE>
</CONTEXTE>
<VERSIONS>
<VERSION etat="{etat}"><LIEN_ART debut="{debut}" etat="{etat}" fin="{fin}" id="{id}" num="{escape(num)}" origine="LEGI"/></VERSION>
</VERSIONS>
<NOTA>{nota_xml}</NOTA>
<BLOC_TEXTUEL>
<CONTENU>{contenu}</CONTENU>
</BLOC_TEXTUEL>
<LIENS>{liens_xml}</LIENS>
</ARTICLE>
"""
    return xml.encode("utf-8")


def make_tar(dossier: Path, nom: str, fichiers: dict[str, bytes]) -> Path:
    """Archive .tar.gz contenant les fichiers donnés (chemin de membre → contenu)."""
    chemin = dossier / nom
    with tarfile.open(chemin, "w:gz") as tf:
        for membre, contenu in fichiers.items():
            info = tarfile.TarInfo(membre)
            info.size = len(contenu)
            tf.addfile(info, io.BytesIO(contenu))
    return chemin
