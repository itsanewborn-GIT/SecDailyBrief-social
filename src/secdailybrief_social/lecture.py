"""Lecture du rapport quotidien déjà produit par SecDailyBrief.

Entrées (lecture seule, aucun réseau) :

- ``<données>/archive/YYYY-MM-DD.txt`` : le rapport texte réellement envoyé ce jour-là ;
- ``<données>/stats.db`` (optionnelle) : table ``cves`` (CVSS, EPSS, KEV, ransomware,
  produit) pour retrouver les faits des CVE citées ;
- ``<données>/ssvc_cache.json`` (optionnel) : décisions SSVC du CISA par CVE.

Le format du rapport est celui de ``veille.render_text`` ; toute ligne inattendue est
ignorée plutôt que devinée, et un rapport sans section « TOP PRIORITIES TODAY » rend une
journée sans candidat (le post le dira), jamais une exception.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
from dataclasses import dataclass
from datetime import date as _date
from pathlib import Path

from . import noms, selection
from .modele import Candidat, Journee

TITRE_PRIORITES = "##### TOP PRIORITIES TODAY #####"

_RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_TOTAL = re.compile(r"(?P<n>\d+)\s+item\(s\)")
_RE_CRITIQUES = re.compile(r"critical:\s*(?P<n>\d+)")
_RE_IMPORTANTS = re.compile(r"important:\s*(?P<n>\d+)")
_RE_NOMBRE_CVE = re.compile(r"(?P<n>\d+)\s+CVE\b")
_RE_CVE = re.compile(r"CVE-\d{4}-\d{4,}")
_RE_CVSS = re.compile(r"^CVSS\s+(?P<v>\d+(?:\.\d+)?)$")
_RE_EPSS_INF = re.compile(r"^EPSS\s*<1\s*%$")
_RE_EPSS = re.compile(r"^EPSS\s+(?P<n>\d+)\s*%$")
_RE_SOURCES = re.compile(r"^(?P<n>\d+)\s+sources?$")
_RE_TTP = re.compile(r"^TTP\s+(?P<t>.+)$")


class JourneeIllisible(ValueError):
    """Le rapport du jour est absent ou n'a pas les en-têtes attendus."""


def _score_fini(valeur: object) -> float | None:
    """Convertit un score numérique fini ; les booléens et débordements sont absents."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return None
    try:
        converti = float(valeur)
    except OverflowError:
        return None
    return converti if math.isfinite(converti) else None


@dataclass(frozen=True)
class PrioriteBrute:
    """Une ligne « TOP PRIORITIES TODAY » encore au format texte du rapport."""

    badges: str
    titre: str
    metriques: str
    qualifiant: str
    lignes: tuple[str, ...]


def valider_date(jour: str) -> str:
    """Refuse toute date qui n'est pas un YYYY-MM-DD réel (pas de chemin dans l'entrée)."""
    if not isinstance(jour, str) or not _RE_DATE.match(jour):
        raise JourneeIllisible(f"date invalide : {jour!r}")
    try:
        _date.fromisoformat(jour)
    except ValueError as exc:
        raise JourneeIllisible(f"date invalide : {jour!r}") from exc
    return jour


def lire_compteurs(entete: str) -> dict[str, int]:
    """Extrait les compteurs de la première ligne du rapport."""
    resultat: dict[str, int] = {}
    for cle, motif in (
        ("total", _RE_TOTAL),
        ("critiques", _RE_CRITIQUES),
        ("importants", _RE_IMPORTANTS),
        ("cves", _RE_NOMBRE_CVE),
    ):
        trouve = motif.search(entete)
        if trouve is None:
            raise JourneeIllisible(f"compteur introuvable dans l'en-tête du rapport : {cle}")
        try:
            resultat[cle] = int(trouve.group("n"))
        except (OverflowError, ValueError) as exc:
            raise JourneeIllisible(
                f"compteur illisible dans l'en-tête du rapport : {cle}"
            ) from exc
    return resultat


def _est_badge(jeton: str) -> bool:
    """Un badge est un emoji ou un mot SSVC ; le titre commence au premier mot réel."""
    if jeton.startswith("SSVC:"):
        return True
    return not any(c.isalnum() for c in jeton)


def _separer_badges(tete: str) -> tuple[str, str]:
    jetons = tete.split(" ")
    index = 0
    for jeton in jetons:
        if _est_badge(jeton):
            index += 1
        else:
            break
    return " ".join(jetons[:index]), " ".join(jetons[index:]).strip()


def _ressemble_a_metriques(interieur: str) -> bool:
    """Un crochet final n'est des métriques que s'il en a la forme (jamais « [Beta] »)."""
    morceaux = [m.strip() for m in interieur.split(" · ") if m.strip()]
    if not morceaux:
        return False
    for morceau in morceaux:
        if (
            _RE_CVSS.match(morceau)
            or _RE_EPSS.match(morceau)
            or _RE_EPSS_INF.match(morceau)
            or _RE_SOURCES.match(morceau)
        ):
            return True
    # Produit seul (le CPE du moteur est en minuscules), éventuellement plusieurs séparés.
    return interieur == interieur.lower() and len(interieur) <= 160


def _separer_metriques(tete: str) -> tuple[str, str, str]:
    """Sépare « titre [métriques] [qualifiant] » en partant de la fin."""
    qualifiant = ""
    metriques = ""
    tete = tete.strip()
    if tete.endswith("]"):
        debut = tete.rfind("[")
        interieur = tete[debut + 1 : -1]
        if interieur.startswith(("TTP ", "Actor ")):
            qualifiant = interieur
            tete = tete[:debut].rstrip()
    if tete.endswith("]"):
        debut = tete.rfind("[")
        interieur = tete[debut + 1 : -1]
        if _ressemble_a_metriques(interieur):
            metriques = interieur
            tete = tete[:debut].rstrip()
    return tete, metriques, qualifiant


def lire_priorites(texte: str) -> list[PrioriteBrute]:
    """Lit le bloc « TOP PRIORITIES TODAY » et rend ses éléments dans l'ordre du rapport."""
    debut = texte.find(TITRE_PRIORITES)
    if debut < 0:
        return []
    reste = texte[debut + len(TITRE_PRIORITES) :]
    fin = reste.find("\n##### ")
    if fin >= 0:
        reste = reste[:fin]
    elements: list[PrioriteBrute] = []
    tete: str | None = None
    lignes: list[str] = []

    def _ajouter() -> None:
        if tete is None:
            return
        badges, apres = _separer_badges(tete)
        titre, metriques, qualifiant = _separer_metriques(apres)
        elements.append(PrioriteBrute(badges, titre, metriques, qualifiant, tuple(lignes)))

    for brute in reste.splitlines():
        if brute.startswith("- "):
            _ajouter()
            tete = brute[2:].strip()
            lignes = []
        elif brute.startswith("  ") and tete is not None:
            ligne = brute.strip()
            if ligne:
                lignes.append(ligne)
    _ajouter()
    return elements


def analyser_metriques(texte: str) -> dict[str, object]:
    """Rend ``produit``, ``cvss``, ``epss``, ``sources`` depuis « … · CVSS 9.8 · 3 sources »."""
    resultat: dict[str, object] = {
        "produit": None,
        "cvss": None,
        "epss": None,
        "sources": None,
    }
    for morceau in texte.split(" · "):
        morceau = morceau.strip()
        if not morceau:
            continue
        trouve = _RE_CVSS.match(morceau)
        if trouve:
            resultat["cvss"] = float(trouve.group("v"))
            continue
        if _RE_EPSS_INF.match(morceau):
            resultat["epss"] = 0.0
            continue
        trouve = _RE_EPSS.match(morceau)
        if trouve:
            try:
                resultat["epss"] = int(trouve.group("n")) / 100
            except (OverflowError, ValueError):
                resultat["epss"] = None
            continue
        trouve = _RE_SOURCES.match(morceau)
        if trouve:
            try:
                resultat["sources"] = int(trouve.group("n"))
            except (OverflowError, ValueError):
                resultat["sources"] = None
            continue
        if resultat["produit"] is None:
            resultat["produit"] = morceau
    return resultat


def _lire_ssvc(chemin: Path) -> dict[str, dict]:
    try:
        brut = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(brut, dict):
        return {}
    return {str(k): v for k, v in brut.items() if isinstance(v, dict)}


def _lire_cves_db(chemin: Path, cves: tuple[str, ...]) -> dict[str, dict]:
    if not cves or not chemin.is_file():
        return {}
    try:
        uri = chemin.resolve().as_uri() + "?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return {}
    try:
        marques = ",".join("?" for _ in cves)
        # Seuls les marqueurs varient; les identifiants CVE restent des parametres lies.
        requete = f"SELECT cve, cvss, epss, kev, ransomware, produit FROM cves WHERE cve IN ({marques})"  # nosec B608
        lignes = conn.execute(requete, cves).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    return {
        ligne[0]: {
            "cvss": ligne[1],
            "epss": ligne[2],
            "kev": bool(ligne[3]),
            "ransomware": bool(ligne[4]),
            "produit": ligne[5],
        }
        for ligne in lignes
    }


def _construire(
    brute: PrioriteBrute,
    rang: int,
    infos_db: dict[str, dict],
    ssvc: dict[str, dict],
) -> Candidat:
    metriques = analyser_metriques(brute.metriques)
    cves = tuple(dict.fromkeys(_RE_CVE.findall(" ".join((brute.titre, *brute.lignes)))))
    ttps: tuple[str, ...] = ()
    trouve = _RE_TTP.match(brute.qualifiant.strip())
    if trouve:
        ttps = tuple(m.strip() for m in trouve.group("t").split(",") if m.strip())
    lien = next((l for l in brute.lignes if l.lower().startswith(("http://", "https://"))), "")
    badges = brute.badges
    etats = [ssvc.get(c, {}) for c in cves if ssvc.get(c)]
    active = "SSVC:active" in badges or any(
        str(e.get("Exploitation") or "").lower() == "active" for e in etats
    )
    automatable = "SSVC:automatable" in badges or any(
        str(e.get("Automatable") or "").lower() == "yes" for e in etats
    )
    kev = any(infos_db.get(c, {}).get("kev") for c in cves)
    ransomware = "🔥" in badges or any(
        infos_db.get(c, {}).get("ransomware") for c in cves
    )
    cvss = _score_fini(metriques["cvss"])
    epss = _score_fini(metriques["epss"])
    produit = metriques["produit"]
    if infos_db:
        valeurs_cvss = [
            score
            for c in cves
            if (score := _score_fini(infos_db.get(c, {}).get("cvss"))) is not None
        ]
        valeurs_epss = [
            score
            for c in cves
            if (score := _score_fini(infos_db.get(c, {}).get("epss"))) is not None
        ]
        if cvss is None and valeurs_cvss:
            cvss = max(valeurs_cvss)
        if epss is None and valeurs_epss:
            epss = max(valeurs_epss)
        if produit is None:
            produit = next(
                (infos_db[c]["produit"] for c in cves if infos_db.get(c, {}).get("produit")), None
            )
    return Candidat(
        titre=brute.titre,
        nom=noms.nom_court(brute.titre, produit if isinstance(produit, str) else None),
        exploitation_active=bool(active),
        automatable=bool(automatable),
        produit=produit if isinstance(produit, str) else None,
        cvss=cvss,
        epss=epss,
        sources=int(metriques["sources"]) if isinstance(metriques["sources"], int) else None,
        kev=bool(kev),
        ransomware=bool(ransomware),
        cves=cves,
        lien=lien,
        ttps=ttps,
        rang=rang,
    )


def _charger_partage(base: Path, jour: str) -> dict | None:
    """Le résumé de partage écrit par le moteur (``partage.json``), s'il est du bon jour.

    Depuis le 19 décembre 2026, le moteur calcule lui-même la sélection et les textes
    X/Bluesky (source unique) et écrit ce fichier à côté de ``rapport.html``. Le dépôt
    social le lit tel quel : il ne recalcule plus rien pour les rapports nouveaux.
    """
    for chemin in (base / "partage.json", base / "archive" / f"{jour}.partage.json"):
        try:
            brut = json.loads(chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (isinstance(brut, dict) and brut.get("date") == jour
                and isinstance(brut.get("textes"), dict)):
            return brut
    return None


def _candidat_du_digest(brut: object) -> Candidat | None:
    """Convertit un candidat du moteur ; ``None`` si sa forme surprend (repli lecture)."""
    if not isinstance(brut, dict):
        return None
    cvss = brut.get("cvss")
    epss = brut.get("epss")
    sources = brut.get("sources")
    rang = brut.get("rang")
    cvss_converti = _score_fini(cvss)
    epss_converti = _score_fini(epss)
    if (cvss is not None and cvss_converti is None) or (
        epss is not None and epss_converti is None
    ):
        return None
    if sources is not None and (isinstance(sources, bool) or not isinstance(sources, int)):
        return None
    if isinstance(rang, bool) or not isinstance(rang, int):
        return None
    cves = brut.get("cves") or []
    ttps = brut.get("ttps") or []
    if not isinstance(cves, list) or not isinstance(ttps, list):
        return None
    titre = str(brut.get("titre") or "")
    nom = str(brut.get("nom") or "")
    produit = brut.get("produit") if isinstance(brut.get("produit"), str) else None
    lien = str(brut.get("lien") or "")
    cves_converties = tuple(str(c) for c in cves)
    ttps_convertis = tuple(str(t) for t in ttps)
    try:
        for valeur in (titre, nom, lien, *cves_converties, *ttps_convertis):
            valeur.encode("utf-8")
        if produit is not None:
            produit.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return Candidat(
        titre=titre,
        nom=nom,
        exploitation_active=bool(brut.get("exploitation_active")),
        automatable=bool(brut.get("automatable")),
        produit=produit,
        cvss=cvss_converti,
        epss=epss_converti,
        sources=sources,
        kev=bool(brut.get("kev")),
        ransomware=bool(brut.get("ransomware")),
        cves=cves_converties,
        lien=lien,
        ttps=ttps_convertis,
        rang=rang,
    )


def _journee_du_digest(digest: dict, jour: str) -> Journee | None:
    """La journée telle que le moteur l'a calculée, ou ``None`` si le digest est incomplet."""
    compteurs = digest.get("compteurs")
    if not isinstance(compteurs, dict):
        return None
    try:
        total = int(compteurs["total"])
        critiques = int(compteurs["critiques"])
        importants = int(compteurs["importants"])
        cves = int(compteurs["cves"])
    except (KeyError, TypeError, ValueError):
        return None
    priorites = tuple(_candidat_du_digest(c) for c in digest.get("priorites") or [])
    retenus = tuple(_candidat_du_digest(c) for c in digest.get("retenus") or [])
    if any(c is None for c in priorites) or any(c is None for c in retenus):
        return None
    return Journee(
        date=jour,
        total=total,
        critiques=critiques,
        importants=importants,
        cves=cves,
        priorites=priorites,  # type: ignore[arg-type]
        retenus=retenus,  # type: ignore[arg-type]
        textes=digest.get("textes"),
    )


def charger_journee(dossier: str | Path, jour: str) -> Journee:
    """Charge le rapport du jour : le digest du moteur d'abord, sinon la lecture historique."""
    valider_date(jour)
    base = Path(dossier)
    chemin = base / "archive" / f"{jour}.txt"
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError as exc:
        raise JourneeIllisible(f"rapport du {jour} introuvable : {chemin}") from exc
    digest = _charger_partage(base, jour)
    if digest is not None:
        journee = _journee_du_digest(digest, jour)
        if journee is not None:
            return journee
    entete = texte.splitlines()[0] if texte else ""
    compteurs = lire_compteurs(entete)
    brutes = lire_priorites(texte)
    ssvc = _lire_ssvc(base / "ssvc_cache.json")
    candidats: list[Candidat] = []
    for rang, brute in enumerate(brutes):
        cves = tuple(dict.fromkeys(_RE_CVE.findall(" ".join((brute.titre, *brute.lignes)))))
        infos = _lire_cves_db(base / "stats.db", cves)
        candidats.append(_construire(brute, rang, infos, ssvc))
    priorites = tuple(candidats)
    return Journee(
        date=jour,
        total=compteurs["total"],
        critiques=compteurs["critiques"],
        importants=compteurs["importants"],
        cves=compteurs["cves"],
        priorites=priorites,
        retenus=selection.retenir(priorites),
    )
