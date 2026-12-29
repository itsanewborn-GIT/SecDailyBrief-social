"""Client X (API v2 officielle) : un seul appel, ``POST /2/tweets``.

L'API X ne connaît pas de clé d'idempotence : un délai dépassé ou une réponse 5xx
laisse un état « incertain » et le post n'est pas renvoyé automatiquement. Seule une
réponse 4xx (refus explicite) autorise une nouvelle tentative.

Le jeton est un jeton OAuth 2.0 de contexte utilisateur (portée ``tweet.write``), passé
en ``Authorization: Bearer`` depuis l'environnement ; il n'est jamais journalisé.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from . import http_borne, redaction
from .erreurs import IssueIncertaine, RefusDefinitif

API_TWEETS = "https://api.x.com/2/tweets"


@dataclass(frozen=True)
class PublicationX:
    """Résultat d'une publication X."""

    id: str


def _code_erreur(corps: bytes) -> str:
    """Code d'erreur court d'une réponse X (``title``/``type``), jamais le message brut."""
    try:
        donnees = json.loads(corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return ""
    if not isinstance(donnees, dict):
        return ""
    for cle in ("title", "type"):
        valeur = donnees.get(cle)
        if isinstance(valeur, str):
            court = valeur.rsplit("/", 1)[-1]
            if court and len(court) <= 64 and court.replace("_", "").replace("-", "").isalnum():
                return court
    return ""


def publier(*, jeton: str, texte: str, transport=http_borne.requete) -> PublicationX:
    """Publie un tweet ; lève :class:`RefusDefinitif` ou :class:`IssueIncertaine`."""
    if not texte.strip():
        raise RefusDefinitif("X : texte vide")
    if redaction.poids_x(texte) > redaction.LIMITE_X:
        raise RefusDefinitif("X : texte au-delà de la limite pondérée de 280")
    charge = json.dumps({"text": texte}).encode("utf-8")
    try:
        reponse = transport(
            API_TWEETS,
            methode="POST",
            corps=charge,
            en_tetes={
                "Authorization": f"Bearer {jeton}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
    except http_borne.ErreurReseau as exc:
        raise IssueIncertaine(f"X API : {type(exc).__name__}") from exc
    if reponse.statut in (200, 201):
        try:
            resultat = json.loads(reponse.corps.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise IssueIncertaine("X API : réponse illisible après envoi") from exc
        identifiant = (
            resultat.get("data", {}).get("id") if isinstance(resultat, dict) else None
        )
        if not isinstance(identifiant, str) or not identifiant:
            raise IssueIncertaine("X API : réponse sans identifiant de tweet")
        return PublicationX(id=identifiant)
    if 400 <= reponse.statut < 500:
        raise RefusDefinitif(
            f"X API : HTTP {reponse.statut} {_code_erreur(reponse.corps)}".strip()
        )
    raise IssueIncertaine(f"X API : HTTP {reponse.statut}")


__all__ = ["API_TWEETS", "PublicationX", "publier"]
