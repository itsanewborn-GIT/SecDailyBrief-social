"""État d'idempotence de la publication : un journal par jour et par réseau.

Règles (elles se testent, elles ne se supposent pas) :

- un état illisible n'est jamais un état vide : on refuse de publier ;
- un jour déjà « publié » ne repart pas, même si le texte a changé entre-temps ;
- un état « en cours » ou « incertain » interdit un renvoi aveugle ;
- un brouillon ou un échec définitif peut être retenté ;
- Bluesky rejoue l'enregistrement du jour sous la même clé (``putRecord``) après
  vérification de son contenu : la reprise y est idempotente par construction.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .stockage import ecrire_atomique

VERSION = 1
ETATS = ("brouillon", "en_cours", "publie", "incertain", "echec")


class EtatIllisible(RuntimeError):
    """Le fichier d'état existe mais ne se lit pas : on ne publie pas à l'aveugle."""


@dataclass(frozen=True)
class Decision:
    """Ce que l'état autorise pour (jour, réseau, texte)."""

    action: str  # "publier" | "deja_publie" | "refuser"
    raison: str


def maintenant() -> str:
    """Horodatage UTC stable en ISO 8601 (secondes, suffixe Z)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def empreinte(texte: str) -> str:
    """SHA-256 hexadécimal du texte envoyé (sert à détecter qu'il a changé depuis)."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


def etat_vide() -> dict:
    return {"version": VERSION, "journees": {}}


def charger(chemin: str | Path) -> dict:
    """Charge l'état ; absent = premier jour, illisible = refus (jamais un état vide)."""
    chemin = Path(chemin)
    try:
        texte = chemin.read_text(encoding="utf-8")
    except FileNotFoundError:
        return etat_vide()
    except OSError as exc:
        raise EtatIllisible(f"état illisible : {chemin} ({exc})") from exc
    try:
        brut = json.loads(texte)
    except ValueError as exc:
        raise EtatIllisible(f"état JSON invalide : {chemin}") from exc
    if not isinstance(brut, dict) or brut.get("version") != VERSION:
        raise EtatIllisible(f"état de version inconnue : {chemin}")
    journees = brut.get("journees")
    if not isinstance(journees, dict):
        raise EtatIllisible(f"état sans objet « journees » : {chemin}")
    for reseaux in journees.values():
        if not isinstance(reseaux, dict):
            raise EtatIllisible(f"état mal formé dans « journees » : {chemin}")
        for entree_reseau in reseaux.values():
            if not isinstance(entree_reseau, dict):
                raise EtatIllisible(f"état mal formé pour un réseau : {chemin}")
            if entree_reseau.get("statut") not in ETATS:
                raise EtatIllisible(
                    f"statut inconnu {entree_reseau.get('statut')!r} : {chemin}"
                )
    return brut


def enregistrer(chemin: str | Path, etat: dict) -> None:
    """Écrit l'état atomiquement (provisoire, fsync, remplacement)."""
    ecrire_atomique(
        chemin, json.dumps(etat, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    )


def entree(etat: dict, jour: str, reseau: str) -> dict | None:
    """L'entrée (jour, réseau) ou ``None`` si rien n'a encore été tenté."""
    journee = etat.get("journees", {}).get(jour, {})
    valeur = journee.get(reseau)
    return valeur if isinstance(valeur, dict) else None


def noter(etat: dict, jour: str, reseau: str, **champs) -> None:
    """Met à jour l'entrée (jour, réseau) et son horodatage de dernière modification."""
    reseaux = etat.setdefault("journees", {}).setdefault(jour, {})
    entree_reseau = reseaux.setdefault(reseau, {})
    entree_reseau.update(champs)
    entree_reseau["maj"] = maintenant()


def decider(
    etat: dict,
    jour: str,
    reseau: str,
    texte: str,
    *,
    reprise_idempotente: bool = False,
) -> Decision:
    """Décide s'il faut publier, s'arrêter, ou refuser (voir l'en-tête du module)."""
    existante = entree(etat, jour, reseau)
    if existante is None:
        return Decision("publier", "aucune publication enregistrée pour ce jour")
    statut = existante.get("statut")
    if statut == "publie":
        if existante.get("empreinte") == empreinte(texte):
            return Decision("deja_publie", "déjà publié pour ce jour")
        return Decision(
            "deja_publie",
            "déjà publié pour ce jour avec un autre texte : pas de renvoi",
        )
    if statut in ("en_cours", "incertain"):
        if reprise_idempotente:
            return Decision(
                "publier",
                "reprise vérifiée sous la même clé de jour (putRecord après getRecord)",
            )
        return Decision(
            "refuser",
            f"statut « {statut} » : issue inconnue, pas de renvoi aveugle",
        )
    if statut in ("brouillon", "echec"):
        return Decision("publier", f"statut « {statut} » : rien n'a été envoyé")
    return Decision("refuser", f"statut inconnu : {statut!r}")
