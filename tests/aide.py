"""Fabriques de candidats et de journées pour les tests unitaires."""

from __future__ import annotations

from secdailybrief_social.modele import Candidat, Journee


def candidat(**champs) -> Candidat:
    base = dict(
        titre="Exemple de faille",
        nom="Exemple",
        exploitation_active=False,
        automatable=False,
        produit=None,
        cvss=None,
        epss=None,
        sources=None,
        kev=False,
        ransomware=False,
        cves=(),
        lien="https://example.org/article",
        ttps=(),
        rang=0,
    )
    base.update(champs)
    return Candidat(**base)


def journee(retenus=(), priorites=None, **champs) -> Journee:
    base = dict(
        date="2026-12-19",
        total=10,
        critiques=3,
        importants=4,
        cves=2,
        priorites=tuple(retenus if priorites is None else priorites),
        retenus=tuple(retenus),
    )
    base.update(champs)
    return Journee(**base)
