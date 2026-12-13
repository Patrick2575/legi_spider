"""Lecture d'un fichier XML de version d'article LEGI."""

import re
from datetime import date

from lxml import etree

from legi_spider.models import ArticleVersion, Lien
from legi_spider.numeros import num_key

_BLOCS = {"p", "br", "tr", "div"}
_ESPACES = re.compile(r"[ \t\r\f\v\xa0]+")
# Pas d'entités externes ni de réseau : les archives viennent de l'extérieur.
_PARSEUR = etree.XMLParser(resolve_entities=False, no_network=True)


def _texte(el: etree._Element | None, chemin: str) -> str:
    if el is None:
        return ""
    trouve = el.findtext(chemin)
    return trouve.strip() if trouve else ""


def _html_interne(contenu: etree._Element | None) -> str:
    if contenu is None:
        return ""
    debut = contenu.text or ""
    return debut + "".join(etree.tostring(enfant, encoding="unicode") for enfant in contenu)


def _vers_texte(contenu: etree._Element | None) -> str:
    """Texte brut : un saut de ligne par bloc, espaces réduits, lignes vides retirées."""
    if contenu is None:
        return ""
    morceaux: list[str] = []

    def parcourir(el: etree._Element) -> None:
        if el.text:
            morceaux.append(el.text)
        for enfant in el:
            tag = enfant.tag if isinstance(enfant.tag, str) else ""
            if tag in _BLOCS:
                morceaux.append("\n")
            parcourir(enfant)
            if tag in _BLOCS:
                morceaux.append("\n")
            if enfant.tail:
                morceaux.append(enfant.tail)

    parcourir(contenu)
    lignes = (_ESPACES.sub(" ", ligne).strip() for ligne in "".join(morceaux).split("\n"))
    return "\n".join(ligne for ligne in lignes if ligne)


def _ou_none(valeur: str | None) -> str | None:
    return valeur or None


def parse_article(data: bytes, source_fichier: str) -> ArticleVersion:
    """Convertit le XML d'une version d'article en ArticleVersion."""
    racine = etree.fromstring(data, _PARSEUR)
    meta = racine.find("META/META_SPEC/META_ARTICLE")
    texte = racine.find("CONTEXTE/TEXTE")
    num = _texte(meta, "NUM")
    chemin = " > ".join(
        (t.text or "").strip() for t in racine.iterfind("CONTEXTE/TEXTE//TITRE_TM") if (t.text or "").strip()
    )
    liens = [
        Lien(
            typelien=el.get("typelien", ""),
            cible_id=_ou_none(el.get("id")),
            cible_texte_id=_ou_none(el.get("cidtexte")),
            libelle=" ".join(etree.tostring(el, method="text", encoding="unicode", with_tail=False).split()),
        )
        for el in racine.iterfind("LIENS/LIEN")
        if el.get("sens") == "source"
    ]
    return ArticleVersion(
        id=_texte(racine, "META/META_COMMUN/ID"),
        texte_id=texte.get("cid", "") if texte is not None else "",
        num=num,
        num_key=num_key(num),
        etat=_texte(meta, "ETAT"),
        date_debut=date.fromisoformat(_texte(meta, "DATE_DEBUT")),
        date_fin=date.fromisoformat(_texte(meta, "DATE_FIN")),
        chemin=chemin,
        contenu_html=_html_interne(racine.find("BLOC_TEXTUEL/CONTENU")),
        contenu_texte=_vers_texte(racine.find("BLOC_TEXTUEL/CONTENU")),
        nota_texte=_vers_texte(racine.find("NOTA/CONTENU")),
        source_fichier=source_fichier,
        liens=liens,
    )
