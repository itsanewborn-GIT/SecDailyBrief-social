"""Noms courts et lisibles pour les produits cités par le rapport.

Le rapport écrit les produits tels que les sources les nomment : « barracuda email
security gateway 300 firmware », « CVE-2026-146868: Mitel MiCollab and MiVoice »,
« FLOWWEAVER Langflow CVE-2026-9198 RCE Exploit ». Un post de 280 caractères ne peut pas
les recopier. Ce module les réduit par des règles explicites et testées, jamais par une
connaissance du jour.
"""

from __future__ import annotations

import re
import unicodedata

#: Abréviations de produits courantes. La clé est une expression régulière insensible à
#: la casse, appliquée avant la mise en forme.
ABREVIATIONS: tuple[tuple[str, str], ...] = (
    (r"\bemail security gateway\b", "ESG"),
    (r"\bsecure email gateway\b", "SEG"),
    (r"\bsecure web gateway\b", "SWG"),
    (r"\bvirtual private network\b", "VPN"),
    (r"\bremote code execution\b", "RCE"),
    (r"\bunified threat management\b", "UTM"),
    (r"\bweb application firewall\b", "WAF"),
    (r"\bendpoint detection and response\b", "EDR"),
    (r"\bsecurity information and event management\b", "SIEM"),
    (r"\bidentity and access management\b", "IAM"),
    (r"\bdata loss prevention\b", "DLP"),
    (r"\bsoftware as a service\b", "SaaS"),
)

#: Mots qui ne sont jamais un nom de produit quand on doit le deviner dans un titre.
GENERIQUES = frozenset(
    {
        "exploit",
        "exploits",
        "exploited",
        "rce",
        "vulnerability",
        "vulnerabilities",
        "critical",
        "cve",
        "remote",
        "code",
        "execution",
        "flaw",
        "flaws",
        "attack",
        "attacks",
        "attackers",
        "zero-day",
        "zeroday",
        "new",
        "the",
        "and",
        "for",
        "with",
        "under",
        "from",
        "via",
        "update",
        "security",
        "advisory",
    }
)

_RE_CVE_TITRE = re.compile(r"^CVE-\d{4}-\d{4,}:\s*(.+)$")
_RE_VERSION = re.compile(r"\b\d+(?:\.\d+)*\b")
_RE_ESPACES = re.compile(r"\s+")
_RE_AND = re.compile(r"\s+and\s+", re.IGNORECASE)
_MOTS_A_RETIRER = frozenset({"firmware", "software", "firmwares"})


def _sans_accents(texte: str) -> str:
    """Retire les diacritiques pour comparer des noms sans dépendre de la casse locale."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(ch for ch in decompose if not unicodedata.combining(ch))


def cle_famille(nom: str) -> frozenset[str]:
    """Jetons servant à reconnaître deux entrées qui parlent du même produit.

    « Mitel MiCollab » et « Mitel MiCollab/MiVoice » partagent ``{mitel, micollab}`` ;
    la version, les mots vides et la ponctuation ne comptent pas.
    """
    texte = _sans_accents(nom.lower())
    texte = _RE_VERSION.sub(" ", texte)
    jetons = re.findall(r"[a-z][a-z0-9]+", texte)
    return frozenset(j for j in jetons if j not in {"and", "the", "des", "les", "pour"})


def meme_famille(a: str, b: str) -> bool:
    """Vrai si deux noms désignent apparemment le même produit (sous-ensemble ou > 50 %)."""
    ta, tb = cle_famille(a), cle_famille(b)
    if not ta or not tb:
        return False
    commun = ta & tb
    if not commun:
        return False
    if commun == ta or commun == tb:
        return True
    return len(commun) / len(ta | tb) >= 0.5


def _majuscules(nom: str) -> str:
    """Met en forme « barracuda esg » → « Barracuda ESG » sans casser les sigles."""
    morceaux = []
    for mot in nom.split():
        if mot.isupper() and len(mot) > 1:
            morceaux.append(mot)
        elif mot[:1].isalpha():
            morceaux.append(mot[:1].upper() + mot[1:].lower())
        else:
            morceaux.append(mot)
    return " ".join(morceaux)


def _depuis_produit(produit: str) -> str:
    texte = _sans_accents(produit).lower()
    texte = _RE_VERSION.sub(" ", texte)
    texte = _RE_ESPACES.sub(" ", texte).strip()
    for motif, sigle in ABREVIATIONS:
        texte = re.sub(motif, sigle, texte, flags=re.IGNORECASE)
    mots = [m for m in texte.split() if m not in _MOTS_A_RETIRER]
    return _majuscules(" ".join(mots))


def _depuis_titre(titre: str) -> str:
    """Dernier recours : le premier nom propre non générique du titre."""
    for brut in re.findall(r"[A-Za-z][A-Za-z0-9.+-]*", titre):
        mot = brut.rstrip(".,;:!?")
        if len(mot) < 3 or mot in {"CVE", "RCE", "RCE."}:
            continue
        if mot.isupper():
            continue  # FLOWWEAVER, CVE, RCE : pas un nom de produit lisible
        if mot.lower() in GENERIQUES:
            continue
        if mot[0].isupper() and any(c.islower() for c in mot):
            return mot
    # Rien de reconnaissable : on garde le début du titre, borné, plutôt que rien.
    court = titre.strip()
    return (court[:24].rstrip() + "…") if len(court) > 24 else (court or "produit inconnu")


def nom_court(titre: str, produit: str | None) -> str:
    """Retourne le nom à écrire dans le post pour ce titre et ce produit.

    L'ordre est : le suffixe du titre CVE s'il existe (« CVE-…: Mitel MiCollab and
    MiVoice »), puis le produit des métriques, puis le titre lui-même.
    """
    titre = titre.strip()
    trouve = _RE_CVE_TITRE.match(titre)
    if trouve:
        nom = trouve.group(1).strip()
        nom = _RE_AND.sub("/", nom)
        return _RE_ESPACES.sub(" ", nom)
    if produit:
        nom = _depuis_produit(produit)
        if nom:
            return nom
    return _depuis_titre(titre)
