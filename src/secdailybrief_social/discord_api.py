"""Client Discord minimal : exécution du webhook du canal, sans bibliothèque tierce.

Le webhook est un secret : son URL suffit à publier. Elle n'est ni journalisée ni
recopiée dans une erreur. Le client n'accepte que les URL officielles
``https://discord.com/api/webhooks/<identifiant>/<jeton>`` ; toute autre destination est
refusée avant l'appel réseau.

Discord ne connaît pas de clé d'idempotence. Une panne de transport ou une réponse 5xx
laisse donc l'issue incertaine : l'état social interdit le renvoi automatique. Un refus
4xx est définitif, et rien n'a été publié.
"""

from __future__ import annotations

import http.client
import json
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import http_borne, redaction
from .erreurs import IssueIncertaine, RefusDefinitif

_CHEMIN_WEBHOOK = re.compile(r"^/api/webhooks/[0-9]{5,32}/[A-Za-z0-9_-]{20,200}$")
_ID_MESSAGE = re.compile(r"^[0-9]{1,20}$")


@dataclass(frozen=True)
class PublicationDiscord:
    """Résultat d'une publication Discord (identifiant du message si fourni)."""

    id: str


def valider_webhook(webhook: str) -> str:
    """Valide l'URL d'un webhook Discord officiel et rend l'URL à appeler.

    Le paramètre ``wait=true`` est ajouté pour recevoir l'identifiant du message créé. Une
    URL avec une requête, un fragment, un port ou des identifiants dans l'autorité est
    refusée : le client ne doit appeler que le point d'entrée documenté.
    """
    if not isinstance(webhook, str) or not webhook:
        raise RefusDefinitif("Discord : URL de webhook manquante")
    try:
        morceaux = urlsplit(webhook)
        port = morceaux.port
    except ValueError as exc:
        raise RefusDefinitif("Discord : URL de webhook invalide") from exc
    if (
        morceaux.scheme != "https"
        or morceaux.hostname != "discord.com"
        or port is not None
        or morceaux.username is not None
        or morceaux.password is not None
        or morceaux.query
        or morceaux.fragment
        or not _CHEMIN_WEBHOOK.fullmatch(morceaux.path)
    ):
        raise RefusDefinitif("Discord : URL de webhook invalide ou non officielle")
    return f"https://discord.com{morceaux.path}?wait=true"


def publier(*, webhook: str, texte: str, transport=http_borne.requete) -> PublicationDiscord:
    """Poste ``texte`` dans le canal du webhook ; lève RefusDefinitif ou IssueIncertaine."""
    if not texte.strip():
        raise RefusDefinitif("Discord : texte vide")
    try:
        texte.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise RefusDefinitif("Discord : texte non encodable en UTF-8") from exc
    if redaction.longueur_utf16(texte) > redaction.LIMITE_DISCORD:
        raise RefusDefinitif("Discord : texte au-delà de la limite de 2 000 unités UTF-16")
    url = valider_webhook(webhook)
    charge = json.dumps(
        {"content": texte, "allowed_mentions": {"parse": []}}
    ).encode("utf-8")
    try:
        reponse = transport(
            url,
            methode="POST",
            corps=charge,
            en_tetes={"Content-Type": "application/json", "Accept": "application/json"},
        )
    except (
        http_borne.ErreurReseau,
        http.client.HTTPException,
        OSError,
        ValueError,
    ) as exc:
        raise IssueIncertaine(f"Discord : {type(exc).__name__}") from exc
    if reponse.statut == 204:
        return PublicationDiscord(id="")
    if reponse.statut != 200:
        if 400 <= reponse.statut < 500:
            raise RefusDefinitif(f"Discord : HTTP {reponse.statut}")
        raise IssueIncertaine(f"Discord : HTTP {reponse.statut}")
    try:
        resultat = json.loads(reponse.corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise IssueIncertaine("Discord : réponse illisible après envoi") from exc
    identifiant = resultat.get("id") if isinstance(resultat, dict) else None
    if not isinstance(identifiant, str) or not _ID_MESSAGE.fullmatch(identifiant):
        raise IssueIncertaine("Discord : réponse sans identifiant de message valide")
    return PublicationDiscord(id=identifiant)


__all__ = ["PublicationDiscord", "publier", "valider_webhook"]
