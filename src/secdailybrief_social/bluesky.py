"""Client Bluesky (AT Protocol) minimal : session, facettes de liens, publication du jour.

La publication utilise ``com.atproto.repo.putRecord`` avec une clé déterministe dérivée
du jour (un TID valide, voir plus bas) après un ``getRecord`` :

- l'enregistrement existe déjà avec le même texte → rien n'est réécrit, on le dit ;
- il existe avec un autre texte → refus, jamais d'écrasement silencieux ;
- il n'existe pas → ``putRecord`` avec cette clé. Une reprise après une réponse perdue
  retombe sur la même clé : pas de second post.

**Le PDS exige que la clé d'un ``app.bsky.feed.post`` soit un TID** (13 caractères
base32-sortable ; « secdaily-2026-12-19 » est refusé en HTTP 400 InvalidRequest,
« Invalid TID string format »). ``rkey(jour)`` dérive donc un TID déterministe de
l'empreinte du jour : même jour → même clé, sans le hasard d'un TID horaire.

Le mot de passe d'application vient de l'environnement (``createSession``) et n'est
jamais journalisé ni recopié dans une erreur.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlencode

from . import http_borne, redaction
from .erreurs import ErreurSociale, IssueIncertaine, RefusDefinitif

PDS = "https://bsky.social"
COLLECTION = "app.bsky.feed.post"
LIMITE_CARACTERES = redaction.LIMITE_BLUESKY
_ALPHABET_TID = "234567abcdefghijklmnopqrstuvwxyz"


@dataclass(frozen=True)
class Publication:
    """Résultat d'une publication Bluesky."""

    uri: str
    cid: str
    deja_presente: bool


def _encoder_tid(nombre: int) -> str:
    """64 bits (< 2^63) → 13 caractères base32-sortable (spec TID de l'AT Protocol)."""
    chiffres = []
    for _ in range(13):
        chiffres.append(_ALPHABET_TID[nombre & 31])
        nombre >>= 5
    return "".join(reversed(chiffres))


def rkey(jour: str) -> str:
    """TID déterministe (13 caractères, base32-sortable) dérivé de la clé du jour.

    L'empreinte SHA-256 tronquée à 63 bits donne un entier valide comme TID du point de
    vue syntaxique (bit de poids fort à 0) ; la même clé redonne toujours le même TID.
    """
    empreinte = hashlib.sha256(jour.encode("utf-8")).digest()
    nombre = int.from_bytes(empreinte[:8], "big") & ((1 << 63) - 1)
    return _encoder_tid(nombre)


def facettes(texte: str) -> list[dict]:
    """Facettes de liens attendues par Bluesky, avec des décalages en octets UTF-8."""
    resultat: list[dict] = []
    for trouve in redaction._RE_URL.finditer(texte):
        url = trouve.group(0)
        uri = url if url.lower().startswith(("https://", "http://")) else "https://" + url
        resultat.append(
            {
                "index": {
                    "byteStart": len(texte[: trouve.start()].encode("utf-8")),
                    "byteEnd": len(texte[: trouve.end()].encode("utf-8")),
                },
                "features": [
                    {"$type": "app.bsky.richtext.facet#link", "uri": uri}
                ],
            }
        )
    return resultat


def _code_erreur(corps: bytes) -> str:
    """Extrait seulement le code d'erreur court d'une réponse ATP (jamais le message)."""
    try:
        donnees = json.loads(corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return ""
    code = donnees.get("error") if isinstance(donnees, dict) else None
    if isinstance(code, str) and len(code) <= 64 and code.replace("_", "").isalnum():
        return code
    return ""


def _horodatage() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def publier(
    *,
    identifiant: str,
    mot_de_passe_app: str,
    texte: str,
    jour: str,
    transport=http_borne.requete,
    horodatage: str | None = None,
) -> Publication:
    """Publie ``texte`` sur Bluesky pour ``jour``. Voir l'en-tête pour l'idempotence."""
    if redaction.longueur_bluesky(texte) > LIMITE_CARACTERES:
        raise ValueError("texte Bluesky au-delà de la limite de 300 caractères")
    cle = rkey(jour)

    # 1. Session (aucune écriture de post : tout échec ici est définitif).
    charge_session = json.dumps(
        {"identifier": identifiant, "password": mot_de_passe_app}
    ).encode("utf-8")
    try:
        reponse = transport(
            PDS + "/xrpc/com.atproto.server.createSession",
            methode="POST",
            corps=charge_session,
            en_tetes={"Content-Type": "application/json", "Accept": "application/json"},
        )
    except http_borne.ErreurReseau as exc:
        raise RefusDefinitif(f"Bluesky createSession : {type(exc).__name__}") from exc
    if reponse.statut != 200:
        raise RefusDefinitif(
            f"Bluesky createSession : HTTP {reponse.statut} {_code_erreur(reponse.corps)}".strip()
        )
    try:
        session = json.loads(reponse.corps.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise RefusDefinitif("Bluesky createSession : réponse illisible") from exc
    did = session.get("did") if isinstance(session, dict) else None
    jeton = session.get("accessJwt") if isinstance(session, dict) else None
    if not isinstance(did, str) or not did.startswith("did:") or not isinstance(jeton, str):
        raise RefusDefinitif("Bluesky createSession : réponse sans did ni accessJwt")
    entetes_auth = {"Authorization": f"Bearer {jeton}", "Accept": "application/json"}

    # 2. L'enregistrement du jour existe-t-il déjà ?
    parametres = urlencode({"repo": did, "collection": COLLECTION, "rkey": cle})
    try:
        reponse = transport(
            PDS + "/xrpc/com.atproto.repo.getRecord?" + parametres,
            methode="GET",
            corps=None,
            en_tetes=entetes_auth,
        )
    except http_borne.ErreurReseau as exc:
        raise RefusDefinitif(f"Bluesky getRecord : {type(exc).__name__}") from exc
    if reponse.statut == 200:
        try:
            existant = json.loads(reponse.corps.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise RefusDefinitif("Bluesky getRecord : réponse illisible") from exc
        valeur = existant.get("value") if isinstance(existant, dict) else None
        texte_existant = valeur.get("text") if isinstance(valeur, dict) else None
        if texte_existant != texte:
            raise RefusDefinitif(
                f"Bluesky : l'enregistrement {cle} existe avec un autre texte ; "
                "pas d'écrasement"
            )
        uri = existant.get("uri")
        cid = existant.get("cid")
        if not isinstance(uri, str) or not isinstance(cid, str):
            raise RefusDefinitif("Bluesky getRecord : réponse sans uri ni cid")
        return Publication(uri=uri, cid=cid, deja_presente=True)
    if reponse.statut == 400 and _code_erreur(reponse.corps) == "RecordNotFound":
        pass
    elif reponse.statut == 400:
        raise RefusDefinitif(
            f"Bluesky getRecord : HTTP 400 {_code_erreur(reponse.corps)}".strip()
        )
    else:
        raise RefusDefinitif(f"Bluesky getRecord : HTTP {reponse.statut}")

    # 3. putRecord sous la clé du jour. Ici seulement, une panne est ambiguë.
    enregistrement = {
        "$type": COLLECTION,
        "text": texte,
        "createdAt": horodatage or _horodatage(),
        "langs": ["en"],
        "facets": facettes(texte),
    }
    charge = {
        "repo": did,
        "collection": COLLECTION,
        "rkey": cle,
        "validate": True,
        "record": enregistrement,
    }
    try:
        reponse = transport(
            PDS + "/xrpc/com.atproto.repo.putRecord",
            methode="POST",
            corps=json.dumps(charge).encode("utf-8"),
            en_tetes={
                "Authorization": f"Bearer {jeton}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
    except http_borne.ErreurReseau as exc:
        raise IssueIncertaine(f"Bluesky putRecord : {type(exc).__name__}") from exc
    if reponse.statut in (200, 201):
        try:
            resultat = json.loads(reponse.corps.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise IssueIncertaine("Bluesky putRecord : réponse illisible") from exc
        uri = resultat.get("uri") if isinstance(resultat, dict) else None
        cid = resultat.get("cid") if isinstance(resultat, dict) else None
        if not isinstance(uri, str) or not isinstance(cid, str):
            raise IssueIncertaine("Bluesky putRecord : réponse sans uri ni cid")
        return Publication(uri=uri, cid=cid, deja_presente=False)
    if 400 <= reponse.statut < 500:
        raise RefusDefinitif(
            f"Bluesky putRecord : HTTP {reponse.statut} {_code_erreur(reponse.corps)}".strip()
        )
    raise IssueIncertaine(f"Bluesky putRecord : HTTP {reponse.statut}")


__all__ = ["Publication", "facettes", "publier", "rkey", "ErreurSociale"]
