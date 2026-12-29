"""Structures de données partagées par la lecture, la sélection et la rédaction."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidat:
    """Une priorité du rapport quotidien, enrichie de ses faits vérifiables.

    Tous les champs viennent du rapport du jour (ligne « TOP PRIORITIES TODAY »), de la
    table ``cves`` de ``stats.db`` ou du cache SSVC. Aucune valeur n'est inventée par le
    rédacteur : ``cvss``, ``epss``, ``exploitation_active``, ``automatable``, ``kev`` et
    ``ransomware`` sont recopiés tels quels.
    """

    titre: str
    nom: str
    exploitation_active: bool
    automatable: bool
    produit: str | None
    cvss: float | None
    epss: float | None
    sources: int | None
    kev: bool
    ransomware: bool
    cves: tuple[str, ...]
    lien: str
    ttps: tuple[str, ...]
    rang: int


@dataclass(frozen=True)
class Journee:
    """Le rapport d'un jour, ses compteurs et les candidats retenus."""

    date: str
    total: int
    critiques: int
    importants: int
    cves: int
    priorites: tuple[Candidat, ...]
    retenus: tuple[Candidat, ...]
    #: Textes de partage calculés par le moteur (``partage.json``) : source unique.
    textes: dict | None = None


@dataclass(frozen=True)
class Composition:
    """Texte prêt pour un réseau et trace de la dégradation appliquée pour tenir la limite."""

    texte: str
    poids: int
    limite: int
    nb_elements: int
    avec_cvss: bool
    variante: str
