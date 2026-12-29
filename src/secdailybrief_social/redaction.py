"""Rédaction du post quotidien pour X, Bluesky, Discord et Telegram.

Les textes publiés sont **en anglais** (décision de l'utilisateur du 19 décembre 2026 :
toucher plus de monde). Le code et la documentation restent en français.

- X compte chaque URL pour 23 caractères (t.co), les caractères latins pour 1 et les
  autres plages pour 2 (règle ``twitter-text``) ; un lien nu ``github.com/…`` est une
  URL comme une autre.
- Bluesky utilise une mesure NFC locale qui ignore les marques combinantes. Elle
  n'implémente pas entièrement UAX #29 : les séquences combinantes atypiques sont hors
  garantie, et cette mesure ne prétend pas reproduire le comptage du PDS.
- Discord (2 000) et Telegram (4 096) sont mesurés en unités UTF-16, de façon
  conservatrice : un caractère hors plan de base compte deux unités.

La limite locale mesurée n'est jamais franchie : on retire d'abord les mentions CVSS
(détail), puis un élément à la fois, jusqu'à ce que le texte tienne. La page HTML, elle,
garde tout.
"""

from __future__ import annotations

from collections.abc import Callable
import re
import unicodedata

from .modele import Candidat, Composition, Journee

LIMITE_X = 280
LIMITE_BLUESKY = 300
LIMITE_DISCORD = 2000
LIMITE_TELEGRAM = 4096
POIDS_URL_X = 23

URL_PAGE = "https://itsanewborn-git.github.io/SecDailyBrief/social/{jour}.html"
URL_CODE = "github.com/itsanewborn-GIT/SecDailyBrief"

_RE_URL = re.compile(
    r"(?:https?://[^\s<>\"']+"
    r"|(?<![\w@./-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(?:/[^\s<>\"']*)?)",
    re.IGNORECASE,
)
_RE_RCE = re.compile(r"(?<![\w])rce(?![\w])|remote code execution", re.IGNORECASE)

#: Formulations factuelles reprises telles quelles du titre source (textes en anglais).
DETAILS_TITRE: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"eras(?:e|es|ed|ing)\s+(?:the\s+)?logs|delete[sd]?\s+(?:the\s+)?logs", re.I),
     "logs erasable"),
    (re.compile(r"authentication\s+bypass", re.I), "authentication bypass"),
    (re.compile(r"privilege\s+escalation", re.I), "privilege escalation"),
    (re.compile(r"path\s+traversal", re.I), "path traversal"),
    (re.compile(r"sql\s+injection", re.I), "SQL injection"),
    (re.compile(r"command\s+injection", re.I), "command injection"),
    (re.compile(r"deseriali[sz]ation", re.I), "deserialization"),
)


def _poids_caractere(caractere: str) -> int:
    """Poids d'un caractère pour X (réplique de la table twitter-text, plages utiles)."""
    code = ord(caractere)
    if code <= 4351 or 8192 <= code <= 8205 or 8208 <= code <= 8223 or 8242 <= code <= 8247:
        return 1
    return 2


def poids_x(texte: str) -> int:
    """Longueur pondérée X : toute URL (même nue) vaut 23, le reste selon twitter-text."""
    total = 0
    position = 0
    for trouve in _RE_URL.finditer(texte):
        total += sum(_poids_caractere(c) for c in texte[position : trouve.start()])
        total += POIDS_URL_X
        position = trouve.end()
    total += sum(_poids_caractere(c) for c in texte[position:])
    return total


def mesure_limite(reseau: str) -> tuple[Callable[[str], int], int]:
    """Renvoie la mesure et la limite du réseau, ou lève ``ValueError`` s'il est inconnu."""
    if reseau == "x":
        return poids_x, LIMITE_X
    if reseau == "bluesky":
        return longueur_bluesky, LIMITE_BLUESKY
    if reseau == "discord":
        return longueur_utf16, LIMITE_DISCORD
    if reseau == "telegram":
        return longueur_utf16, LIMITE_TELEGRAM
    raise ValueError(f"réseau inconnu : {reseau!r}")


def longueur_bluesky(texte: str) -> int:
    """Mesure locale NFC hors marques combinantes, sans implémenter UAX #29.

    Les séquences combinantes atypiques restent hors garantie ; ce n'est pas une
    reproduction du comptage effectué par le PDS Bluesky.
    """
    return sum(1 for c in unicodedata.normalize("NFC", texte) if not unicodedata.combining(c))


def longueur_utf16(texte: str) -> int:
    """Nombre d'unités UTF-16, mesure conservatrice des messages Discord et Telegram."""
    return len(texte.encode("utf-16-le", errors="surrogatepass")) // 2


def _evoque_rce(candidat: Candidat) -> bool:
    return bool(_RE_RCE.search(f"{candidat.titre} {candidat.nom}"))


def qualifier(candidat: Candidat, avec_cvss: bool = True) -> str:
    """Formule les faits du candidat en une expression courte et anglaise, sans extrapoler.

    « automatable RCE » remplace « actively exploited » quand les deux sont vrais et
    que le titre annonce une exécution de code à distance : c'est le fait le plus
    actionnable, et c'est le choix de l'exemple validé du 19 décembre (traduit en
    anglais sur demande de l'utilisateur le même jour).
    """
    morceaux: list[str] = []
    rce = _evoque_rce(candidat)
    if candidat.automatable and rce:
        morceaux.append("automatable RCE")
    elif candidat.exploitation_active:
        morceaux.append("actively exploited")
    elif candidat.kev:
        morceaux.append("known exploited (KEV)")
    if candidat.ransomware and "ransomware" not in morceaux:
        morceaux.append("ransomware")
    for motif, libelle in DETAILS_TITRE:
        if motif.search(candidat.titre) and libelle not in morceaux:
            morceaux.append(libelle)
    if candidat.automatable and not rce:
        morceaux.append("automatable")
    if not morceaux:
        morceaux.append("critical flaw")
    texte = ", ".join(morceaux)
    if avec_cvss and candidat.cvss is not None:
        texte += f" (CVSS {candidat.cvss:.1f})"
    return texte


def _assembler(
    journee: Journee,
    candidats: tuple[Candidat, ...],
    url_page: str,
    avec_cvss: bool,
) -> str:
    entete = (
        f"Today: {journee.critiques} critical alerts / {journee.total}. Infra risk:"
    )
    lignes = [entete]
    for candidat in candidats:
        lignes.append(f"- {candidat.nom}: {qualifier(candidat, avec_cvss=avec_cvss)}")
    lignes.append(f"Details: {url_page}")
    lignes.append(f"Code: {URL_CODE}")
    return "\n".join(lignes)


def _composer(
    journee: Journee,
    url_page: str,
    limite: int,
    mesure,
) -> Composition:
    retenus = journee.retenus
    for nb in range(len(retenus), -1, -1):
        for avec_cvss in ((True, False) if nb else (False,)):
            texte = _assembler(journee, retenus[:nb], url_page, avec_cvss)
            poids = mesure(texte)
            if poids <= limite:
                if nb == len(retenus) and (avec_cvss or all(c.cvss is None for c in retenus)):
                    variante = "complet"
                else:
                    variante = f"{nb}/{len(retenus)} éléments" + (
                        "" if avec_cvss else ", sans CVSS"
                    )
                return Composition(
                    texte=texte,
                    poids=poids,
                    limite=limite,
                    nb_elements=nb,
                    avec_cvss=avec_cvss,
                    variante=variante,
                )
    raise AssertionError("même le texte sans élément dépasse la limite")  # pragma: no cover


def texte_x(journee: Journee, url_page: str) -> Composition:
    """Compose le texte X du jour, garanti ≤ 280 caractères pondérés."""
    return _composer(journee, url_page, LIMITE_X, poids_x)


def texte_bluesky(journee: Journee, url_page: str) -> Composition:
    """Compose le texte Bluesky du jour, garanti ≤ 300 caractères."""
    return _composer(journee, url_page, LIMITE_BLUESKY, longueur_bluesky)


def texte_discord(journee: Journee, url_page: str) -> Composition:
    """Compose le texte Discord du jour, garanti ≤ 2 000 unités UTF-16."""
    return _composer(journee, url_page, LIMITE_DISCORD, longueur_utf16)


def texte_telegram(journee: Journee, url_page: str) -> Composition:
    """Compose le texte Telegram du jour, garanti ≤ 4 096 unités UTF-16."""
    return _composer(journee, url_page, LIMITE_TELEGRAM, longueur_utf16)


def url_page(jour: str) -> str:
    """URL publique de la page du jour (gabarit GitHub Pages du dépôt programme)."""
    return URL_PAGE.format(jour=jour)
