"""Sélection explicite des failles mises en avant par le post quotidien.

La règle est volontairement lisible et stable d'un jour à l'autre (elle reste à faire
valider par l'utilisateur, comme le reste du chantier) :

1. On ne part que des « TOP PRIORITIES TODAY » du rapport — jamais d'une collecte ou
   d'un classement recalculé.
2. Deux lignes qui désignent le même produit sont fusionnées (Mitel MiCollab et Mitel
   MiCollab/MiVoice) ; on garde la plus grave et on réunit les signaux.
3. On classe par score : l'exploitation active d'abord (SSVC), puis KEV, ransomware,
   automatisation, CVSS, EPSS, nombre de sources, et un bonus « infrastructure »
   (passerelle, pare-feu, VPN, sauvegarde, identité, bord de réseau, OT…).
4. On retient au plus trois produits. Si aucune exploitation active n'est signalée, le
   classement s'applique quand même : c'est le score, jamais une certitude de destruction.

Un score plus haut ne prédit pas une attaque : il ordonne seulement ce qui est montré.
"""

from __future__ import annotations

import re
from dataclasses import replace

from . import noms
from .modele import Candidat

PLAFOND = 3

#: Termes qui signalent un composant dont la compromission peut perturber une
#: infrastructure (bord de réseau, messagerie, accès distant, socle, sauvegarde…).
MOTS_INFRA: tuple[str, ...] = (
    "email security gateway",
    "email gateway",
    "secure email gateway",
    "gateway",
    "passerelle",
    "firewall",
    "pare-feu",
    "vpn",
    "virtual private network",
    "remote access",
    "acces distant",
    "remote desktop",
    "router",
    "routeur",
    "switch",
    "commutateur",
    "load balancer",
    "reverse proxy",
    "proxy",
    "edge device",
    "hypervisor",
    "hyperviseur",
    "backup",
    "sauvegarde",
    "active directory",
    "domain controller",
    "identity provider",
    "kubernetes",
    "container",
    "dns",
    "bgp",
    "scada",
    "ics",
    "citrix",
    "netscaler",
    "fortigate",
    "big-ip",
    "exchange server",
    "erp",
)

_RE_MOTS_INFRA = tuple(
    re.compile(r"(?<![\w])" + re.escape(m) + r"(?![\w])") for m in MOTS_INFRA
)


def est_infra(candidat: Candidat) -> bool:
    """Vrai si le nom, le produit ou le titre évoque un composant d'infrastructure."""
    texte = " ".join(
        filter(None, (candidat.nom, candidat.produit, candidat.titre, " ".join(candidat.cves)))
    )
    texte = noms._sans_accents(texte.lower())
    return any(motif.search(texte) for motif in _RE_MOTS_INFRA)


def score(candidat: Candidat) -> int:
    """Score de classement (pas une probabilité, pas une gravité officielle)."""
    total = 0
    if candidat.exploitation_active:
        total += 100
    if candidat.kev:
        total += 10
    if candidat.ransomware:
        total += 20
    if candidat.automatable:
        total += 15
    if candidat.cvss is not None:
        if candidat.cvss >= 9:
            total += 24
        elif candidat.cvss >= 7:
            total += 12
    if candidat.epss is not None and candidat.epss >= 0.5:
        total += 8
    if candidat.sources is not None and candidat.sources >= 3:
        total += 3
    if est_infra(candidat):
        total += 18
    return total


def _fusionner(groupe: list[Candidat]) -> Candidat:
    """Fusionne des lignes du même produit : la plus grave porte le nom, les signaux s'unissent."""
    representant = max(
        groupe,
        key=lambda c: (c.cvss if c.cvss is not None else -1.0, -c.rang),
    )
    cvss = [c.cvss for c in groupe if c.cvss is not None]
    epss = [c.epss for c in groupe if c.epss is not None]
    sources = [c.sources for c in groupe if c.sources is not None]
    cves: tuple[str, ...] = tuple(sorted({cve for c in groupe for cve in c.cves}))
    return replace(
        representant,
        exploitation_active=any(c.exploitation_active for c in groupe),
        automatable=any(c.automatable for c in groupe),
        kev=any(c.kev for c in groupe),
        ransomware=any(c.ransomware for c in groupe),
        cvss=max(cvss) if cvss else None,
        epss=max(epss) if epss else None,
        sources=max(sources) if sources else None,
        cves=cves,
        rang=min(c.rang for c in groupe),
    )


def regrouper(candidats: list[Candidat] | tuple[Candidat, ...]) -> list[Candidat]:
    """Fusionne les candidats qui désignent le même produit (voir :mod:`noms`)."""
    groupes: list[list[Candidat]] = []
    for candidat in candidats:
        for groupe in groupes:
            if any(noms.meme_famille(candidat.nom, membre.nom) for membre in groupe):
                groupe.append(candidat)
                break
        else:
            groupes.append([candidat])
    return [_fusionner(groupe) for groupe in groupes]


def retenir(
    candidats: list[Candidat] | tuple[Candidat, ...], plafond: int = PLAFOND
) -> tuple[Candidat, ...]:
    """Rend les candidats retenus, dans l'ordre du post (au plus ``plafond``)."""
    uniques = regrouper(candidats)
    classes = sorted(uniques, key=lambda c: (-score(c), c.rang))
    return tuple(classes[: max(0, plafond)])
