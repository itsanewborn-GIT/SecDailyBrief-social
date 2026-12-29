"""Client Telegram minimal : ``POST /bot<jeton>/sendMessage``.

Le jeton et l'identifiant de conversation viennent de l'environnement ; ils ne sont
jamais journalisés ni recopiés dans une erreur. Le jeton doit avoir la forme d'un jeton
de bot Telegram, ce qui interdit aussi toute injection dans le chemin de l'URL.

Telegram n'offre pas de clé d'idempotence pour ``sendMessage`` : une panne de transport ou
une réponse 5xx laisse l'issue incertaine et l'état social interdit le renvoi
automatique. Un refus 4xx est définitif.
"""

from __future__ import annotations

import http.client
import json
import re
from dataclasses import dataclass

from . import http_borne, redaction
from .erreurs import IssueIncertaine, RefusDefinitif

_JETON = re.compile(r"^[0-9]{5,15}:[A-Za-z0-9_-]{20,}$")
_CHAT_NUMERIQUE = re.compile(r"^-?[0-9]{1,20}$")
_CHAT_NOM = re.compile(r"^@[A-Za-z][A-Za-z0-9_]{4,31}$")


@dataclass(frozen=True)
class PublicationTelegram:
    """Résultat d'une publication Telegram."""

    message_id: int


def valider_destination(jeton: str, chat: str) -> tuple[str, str]:
    """Valide le jeton et la conversation ; rend les valeurs à utiliser."""
    if not isinstance(jeton, str) or not _JETON.fullmatch(jeton):
        raise RefusDefinitif("Telegram : jeton de bot invalide")
    if not isinstance(chat, str) or not (
        _CHAT_NUMERIQUE.fullmatch(chat) or _CHAT_NOM.fullmatch(chat)
    ):
        raise RefusDefinitif("Telegram : identifiant de conversation invalide")
    return jeton, chat


def _url(jeton: str) -> str:
    return f"https://api.telegram.org/bot{jeton}/sendMessage"


def publier(
    *, jeton: str, chat: str, texte: str, transport=http_borne.requete
) -> PublicationTelegram:
    """Poste ``texte`` dans ``chat`` ; lève RefusDefinitif ou IssueIncertaine."""
    if not texte.strip():
        raise RefusDefinitif("Telegram : texte vide")
    try:
        texte.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise RefusDefinitif("Telegram : texte non encodable en UTF-8") from exc
    if redaction.longueur_utf16(texte) > redaction.LIMITE_TELEGRAM:
        raise RefusDefinitif(
            "Telegram : texte au-delà de la limite de 4 096 unités UTF-16"
        )
    jeton_valide, chat_valide = valider_destination(jeton, chat)
    charge = json.dumps(
        {"chat_id": chat_valide, "text": texte, "disable_web_page_preview": False}
    ).encode("utf-8")
    try:
        reponse = transport(
            _url(jeton_valide),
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
        raise IssueIncertaine(f"Telegram : {type(exc).__name__}") from exc
    if 400 <= reponse.statut < 500:
        raise RefusDefinitif(f"Telegram : HTTP {reponse.statut}")
    if reponse.statut != 200:
        raise IssueIncertaine(f"Telegram : HTTP {reponse.statut}")
    try:
        resultat = json.loads(reponse.corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise IssueIncertaine("Telegram : réponse illisible après envoi") from exc
    if not isinstance(resultat, dict) or resultat.get("ok") is not True:
        raise IssueIncertaine("Telegram : réponse sans confirmation d'envoi")
    message = resultat.get("result")
    message_id = message.get("message_id") if isinstance(message, dict) else None
    if type(message_id) is not int or not 1 <= message_id <= 2**63 - 1:
        raise IssueIncertaine("Telegram : réponse sans identifiant de message valide")
    return PublicationTelegram(message_id=message_id)


__all__ = ["PublicationTelegram", "publier", "valider_destination"]
