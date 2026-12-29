"""Alertes horaires : ce que le moteur a signalé de nouveau pendant la journée.

Le moteur, en mode ``--alerte`` (désormais toutes les heures), ajoute à
``<données>/alertes_envoyees.json`` les clés de ce qu'il vient d'alerter : le lien de
l'article, ceux de « also covered », et ``cve:<id>``. On compare cette liste aux clés
déjà vues (état social, ``alertes_vues``) : chaque ``cve:`` nouveau devient un post
anglais « 🚨 New #Cybersecurity alerts » suivi de lignes compactes.

Le titre, la source et le score sont relus dans la ligne ``major`` que le moteur écrit
dans ``journal.log`` au même passage (retrouvée par l'identifiant CVE). Cette ligne est
tronquée à 90 caractères par le moteur : on ne complète pas la suite. Sans ligne
retrouvée, l'alerte reste le CVE seul — factuel, plus court.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import http_borne, redaction
from .modele import Composition

_RE_MAJOR = re.compile(
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\s+\w+\s+major\s+(?P<score>\d+)\s+"
    r"\[(?P<source>[^\]]+)\]\s+(?P<titre>.+?)\s*$"
)
_RE_CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")
_CVE_LONGUEUR_MAX = 32
_RE_ID_ALERTE = re.compile(r"\b(?:WID-SEC-[A-Za-z0-9-]+|GHSA-[a-z0-9-]+)\b", re.IGNORECASE)
_RE_MOT_ALERTE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9][A-Za-zÀ-ÖØ-öø-ÿ0-9_.+/-]*")
_RE_LIEN_ISGD = re.compile(r"^https://is\.gd/[A-Za-z0-9_-]{4,32}$")
ENTETE_ALERTES = "🚨 New #Cybersecurity alerts"
_ALERT_MOTS_VIDES = frozenset("""
a an the and or for to of in on with from by as at into through than then also more most
such not no if while which who whom whose what where how when could can may might will would
should does do did done is are was were be been being has have had it its this that these
those all any other others new latest update updated vulnerability vulnerabilities security
issue issues flaw flaws affected affecting affects allow allows allowed before after via
using contains contain containing found detected identified exists exist version versions
prior multiple
""".split())
_LIENS_COURTS: dict[str, str] = {}
RESUME_ALERTE_MAX = 240


def _cve_valide(valeur: object) -> str | None:
    """Un identifiant CVE strictement conforme et de longueur bornée, sinon ``None``."""
    if not isinstance(valeur, str):
        return None
    cve = valeur.strip()
    if len(cve) > _CVE_LONGUEUR_MAX or _RE_CVE.fullmatch(cve) is None:
        return None
    return cve


def _cve_de_cle(cle: object) -> str | None:
    """Extrait un CVE valide d'une clé ``cve:...`` ; toute autre clé est ignorée."""
    if not isinstance(cle, str) or not cle.startswith("cve:"):
        return None
    return _cve_valide(cle[4:])


@dataclass(frozen=True)
class Major:
    """Une ligne « major » du journal du moteur."""

    score: int
    source: str
    titre: str


@dataclass(frozen=True)
class Alerte:
    """Un fait alerté, prêt à être rédigé (anglais)."""

    cle: str  # identifiant stable : le CVE, ou un empreinte du titre
    cve: str | None
    titre: str
    source: str | None
    score: int | None
    lien: str | None


@dataclass(frozen=True)
class AlertePubliee:
    """Une alerte immédiate réellement livrée, publiée en tête du HTML du jour."""

    identifiant: str
    type: str
    publiee_le: str
    titre: str
    source: str
    score: int | None
    gravite: str | None
    cves: tuple[str, ...]
    lien: str | None
    autres: tuple[tuple[str, str], ...]
    resume: str = ""


def ancre_alerte(identifiant: str) -> str:
    """Même fragment HTML que le moteur : la carte portant cet identifiant est la cible."""
    texte = str(identifiant)
    if texte.startswith("cve:"):
        texte = "CVE-" + texte[4:] if not texte[4:].upper().startswith("CVE-") else texte[4:]
    elif texte.startswith("ai:"):
        texte = "ai-" + texte[3:]
    elif texte.startswith("lien:"):
        reste = texte[5:]
        if not _RE_ID_ALERTE.fullmatch(reste):
            texte = "lien-" + hashlib.sha1(
                reste.encode("utf-8"), usedforsecurity=False
            ).hexdigest()[:10]
        else:
            texte = reste
    return "alerte-" + re.sub(r"[^A-Za-z0-9_-]+", "-", texte).strip("-")


def raccourcir_lien(url: str, *, timeout: float = 5.0) -> str:
    """Raccourcit via is.gd ; toute panne ou réponse inattendue laisse l'URL complète."""
    if url in _LIENS_COURTS:
        return _LIENS_COURTS[url]
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        return url
    requete = "https://is.gd/create.php?" + urllib.parse.urlencode(
        {"format": "simple", "url": url})
    try:
        reponse = http_borne.requete(requete, delai=timeout, plafond=200)
        if reponse.statut != 200:
            return url
        court = reponse.corps.decode("ascii", "replace").strip()
    except Exception:  # noqa: BLE001 - un raccourcisseur ne doit jamais bloquer une alerte
        return url
    if not _RE_LIEN_ISGD.fullmatch(court) or len(court) >= len(url):
        return url
    _LIENS_COURTS[url] = court
    return court


def mots_cles_alerte(texte: str, complements=(), *, max_mots: int = 5) -> tuple[str, ...]:
    """Quatre ou cinq mots-clés du titre, complétés par les faits courts disponibles."""
    brut = re.sub(r"\[[^\]]*\]", " ", str(texte or ""))
    brut = re.sub(r"\bCVE-\d{4}-\d{4,}\b\s*:?", " ", brut, flags=re.IGNORECASE)
    mots: list[str] = []
    vus: set[str] = set()
    for trouve in _RE_MOT_ALERTE.findall(brut):
        mot = trouve.strip("._-")
        cle = mot.casefold()
        if len(mot) < 2 or cle in _ALERT_MOTS_VIDES or cle in vus:
            continue
        vus.add(cle)
        mots.append(mot)
        if len(mots) >= max_mots:
            break
    for complement in complements:
        if len(mots) >= 4:
            break
        propre = " ".join(str(complement).split())
        cle = propre.casefold()
        if len(propre) >= 2 and cle not in vus:
            vus.add(cle)
            mots.append(propre)
    return tuple(mots[:max_mots])


def resume_alerte_courte(alerte: Alerte) -> str:
    """Une ligne : numéro KEV/CVE puis quatre ou cinq mots-clés (titre déjà connu du journal)."""
    complements: list[str] = []
    if alerte.source and "kev" in alerte.source.casefold():
        complements.append("known exploited")
    if alerte.source:
        complements.append(alerte.source)
    if alerte.score is not None:
        complements.append(f"score {alerte.score}")
    mots = mots_cles_alerte(alerte.titre, complements)
    if alerte.cve:
        identifiant = ("KEV " if alerte.source and "kev" in alerte.source.casefold() else "")
        identifiant += alerte.cve
    else:
        trouve = _RE_ID_ALERTE.search(str(alerte.lien or ""))
        identifiant = trouve.group(0).upper() if trouve else (alerte.source or alerte.cle)
    return f"{identifiant}: {', '.join(mots)}"


def lien_lot(jour: str, alertes: list[Alerte] | tuple[Alerte, ...]) -> str:
    """Page du jour + ancre de la première alerte du lot (le lot est en tête de page)."""
    url = redaction.url_page(jour)
    if alertes:
        premiere = alertes[0]
        identifiant = "cve:" + premiere.cve if premiere.cve else ""
        if not identifiant:
            trouve = _RE_ID_ALERTE.search(str(premiere.lien or ""))
            identifiant = "lien:" + trouve.group(0).upper() if trouve else ""
        if identifiant:
            url += "#" + ancre_alerte(identifiant)
    return url


def lire_cles(dossier: str | Path) -> list[str]:
    """Liste des clés d'alerte du moteur ; fichier absent ou illisible → liste vide."""
    chemin = Path(dossier) / "alertes_envoyees.json"
    try:
        brut = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(brut, list):
        return []
    cles: list[str] = []
    for x in brut:
        if not isinstance(x, str):
            continue
        if x.startswith("cve:"):
            cve = _cve_de_cle(x)
            if cve is not None:
                cles.append(f"cve:{cve}")
        else:
            cles.append(x)
    return cles


def _lien_public(valeur: object) -> str | None:
    if isinstance(valeur, str) and valeur.lower().startswith(("https://", "http://")):
        if not any(c.isspace() or ord(c) < 32 for c in valeur):
            return valeur
    return None


def lire_publiees(dossier: str | Path, jour: str) -> list[AlertePubliee]:
    """Alertes livrées du jour, les plus récentes d'abord ; fichier absent → liste vide.

    ``alertes_publiees.json`` est écrit par le moteur après une livraison réussie.
    Le lecteur ne fait aucune confiance à sa forme : entrées inconnues, dates invalides
    ou liens non http(s) sont écartés, tout le reste est rendu échappé par ``page``.
    """
    try:
        brut = json.loads((Path(dossier) / "alertes_publiees.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(brut, dict) or not isinstance(brut.get("alertes"), list):
        return []
    resultat: list[AlertePubliee] = []
    for item in brut["alertes"]:
        if not isinstance(item, dict):
            continue
        quand = item.get("publiee_le")
        if not isinstance(quand, str):
            continue
        try:
            instant = datetime.fromisoformat(quand.replace("Z", "+00:00"))
        except ValueError:
            continue
        if instant.date().isoformat() != jour:
            continue
        type_alerte = item.get("type")
        if type_alerte not in ("cyber", "ai"):
            continue
        titre = " ".join(str(item.get("titre") or "").split())
        if not titre:
            continue
        score = item.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, type(None))):
            score = None
        gravite = item.get("gravite")
        cves = item.get("cves")
        autres = item.get("autres")
        resume_brut = item.get("resume")
        resume = " ".join(resume_brut.split()) if isinstance(resume_brut, str) else ""
        if len(resume) > RESUME_ALERTE_MAX:
            coupe = resume[:RESUME_ALERTE_MAX - 1].rstrip()
            if " " in coupe:
                coupe = coupe.rsplit(" ", 1)[0].rstrip()
            resume = coupe + "…"
        resultat.append(
            AlertePubliee(
                identifiant=str(item.get("id") or ""),
                type=type_alerte,
                publiee_le=quand,
                titre=titre,
                source=str(item.get("source") or "unknown source"),
                score=score if type_alerte == "cyber" else None,
                gravite=str(gravite) if isinstance(gravite, str) and gravite else None,
                cves=tuple(str(c) for c in cves if isinstance(c, str) and _RE_CVE.fullmatch(c))
                if isinstance(cves, (list, tuple)) else (),
                lien=_lien_public(item.get("lien")),
                autres=tuple(
                    (str(a.get("source") or a.get("lien") or "source"), lien)
                    for a in (autres if isinstance(autres, list) else [])
                    if isinstance(a, dict) and (lien := _lien_public(a.get("lien")))
                ),
                resume=resume,
            )
        )
    return sorted(
        resultat,
        key=lambda alerte: datetime.fromisoformat(
            alerte.publiee_le.replace("Z", "+00:00")
        ).astimezone(timezone.utc),
        reverse=True,
    )


def lire_majors(dossier: str | Path) -> list[Major]:
    """Lignes « major … [source] titre » du journal, dans l'ordre du fichier."""
    chemin = Path(dossier) / "journal.log"
    majors: list[Major] = []
    try:
        with open(chemin, "r", encoding="utf-8", errors="replace") as flux:
            for ligne in flux:
                trouve = _RE_MAJOR.match(ligne.rstrip("\r\n"))
                if trouve:
                    majors.append(
                        Major(
                            score=int(trouve.group("score")),
                            source=trouve.group("source").strip(),
                            titre=trouve.group("titre").strip(),
                        )
                    )
    except OSError:
        return []
    return majors


def _sans_cve(texte: str) -> str:
    return " ".join(texte.split())


def _cle_fallback(titre: str) -> str:
    return "t-" + hashlib.sha256(titre.encode("utf-8")).hexdigest()[:12]


def construire_alertes(
    nouvelles_cles: list[str] | tuple[str, ...], majors: list[Major] | tuple[Major, ...]
) -> list[Alerte]:
    """Transforme les clés nouvelles en alertes rédigées (une par CVE nouveau)."""
    alertes: list[Alerte] = []
    vues: set[str] = set()
    for cle in nouvelles_cles:
        cve = _cve_de_cle(cle)
        if cve is None or cve in vues:
            continue
        vues.add(cve)
        major = next((m for m in majors if cve in m.titre), None)
        titre = _sans_cve(major.titre) if major else cve
        source = major.source if major else None
        score = major.score if major else None
        lien = next(
            (
                k
                for k in nouvelles_cles
                if k.lower().startswith(("http://", "https://")) and cve in k
            ),
            None,
        )
        alertes.append(Alerte(cle=cve, cve=cve, titre=titre, source=source, score=score, lien=lien))
    lien_article = any(
        isinstance(cle, str) and cle.lower().startswith(("http://", "https://"))
        for cle in nouvelles_cles
    )
    if not alertes and lien_article and majors:
        # Article sans CVE (rare) : la dernière ligne major est le seul fait dont on dispose.
        major = majors[-1]
        trouve = _RE_CVE.search(major.titre)
        cve = _cve_valide(trouve.group(0)) if trouve else None
        alertes.append(
            Alerte(
                cle=cve or _cle_fallback(major.titre),
                cve=cve,
                titre=_sans_cve(major.titre),
                source=major.source,
                score=major.score,
                lien=next(
                    (k for k in nouvelles_cles if k.lower().startswith(("http://", "https://"))),
                    None,
                ),
            )
        )
    return alertes


def titre_affiche(alerte: Alerte) -> str:
    """Le CVE en tête s'il n'est pas déjà dans le titre."""
    if alerte.cve and alerte.cve not in alerte.titre:
        return f"{alerte.cve}: {alerte.titre}"
    return alerte.titre


def composer_lot(
    lot: list[Alerte] | tuple[Alerte, ...],
    url_page: str,
    reseau: str,
    *,
    raccourcir=None,
) -> Composition:
    """Un message compact par lot : identifiants + mots-clés, plusieurs alertes si possible.

    Le lien unique est raccourci si un raccourcisseur est fourni et répond. Si tous les
    résumés ne tiennent pas, on en affiche autant que la limite le permet et le reste est
    sur la page ; le message ne dépasse jamais la limite du réseau.
    """
    if not lot:
        raise ValueError("un lot sans alerte n'a rien à partager")
    mesure, limite = redaction.mesure_limite(reseau)
    url = url_page
    if callable(raccourcir):
        try:
            court = raccourcir(url)
        except Exception:  # noqa: BLE001 - repli obligatoire sur l'URL complète
            court = None
        if isinstance(court, str) and court.startswith(("https://", "http://")) and len(court) < len(url):
            url = court
    resumes = [resume_alerte_courte(alerte) for alerte in lot]

    def assembler(inclus: int, *, coupe: int | None = None) -> str:
        lignes = [ENTETE_ALERTES]
        for index in range(inclus):
            ligne = resumes[index]
            if coupe is not None and index == inclus - 1 and len(ligne) > coupe:
                ligne = ligne[:max(8, coupe)].rstrip(" ,") + "…"
            lignes.append(f"- {ligne}")
        if inclus < len(lot):
            lignes.append(f"+{len(lot) - inclus} more on the page")
        lignes.append(f"Details: {url}")
        return "\n".join(lignes)

    for inclus in range(len(lot), 0, -1):
        texte = assembler(inclus)
        poids = mesure(texte)
        if poids <= limite:
            return Composition(
                texte=texte, poids=poids, limite=limite, nb_elements=inclus,
                avec_cvss=False,
                variante="complet" if inclus == len(lot) else f"{inclus}/{len(lot)} avec lien",
            )
    longueur = len(resumes[0])
    while longueur > 8:
        texte = assembler(1, coupe=longueur)
        poids = mesure(texte)
        if poids <= limite:
            return Composition(
                texte=texte, poids=poids, limite=limite, nb_elements=1,
                avec_cvss=False, variante=f"1/{len(lot)} tronqué avec lien",
            )
        longueur -= 4
    raise AssertionError("même le résumé le plus court dépasse la limite")  # pragma: no cover


def composer_alerte(alerte: Alerte, url_page: str, reseau: str, *, raccourcir=None) -> Composition:
    """Compatibilité : un message d'alerte est le cas particulier d'un lot d'une alerte."""
    return composer_lot([alerte], url_page, reseau, raccourcir=raccourcir)
