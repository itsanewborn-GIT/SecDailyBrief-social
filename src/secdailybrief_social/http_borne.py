"""Appel HTTP sortant borné, sans redirection, pour les deux clients de publication.

- destination imposée : HTTPS uniquement ;
- toute redirection (3xx) est refusée : un en-tête ``Authorization`` ne doit jamais
  suivre une nouvelle origine ;
- la réponse est lue en flux, au plus ``PLAFOND_REPONSE`` octets, et le délai total est
  contrôlé entre deux blocs ;
- le corps d'une erreur HTTP n'est jamais recopié dans un message.
"""

from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

PLAFOND_REPONSE = 1 << 20  # 1 Mio : une réponse XRPC de publication fait quelques Ko
DELAI_S = 30.0
USER_AGENT = "SecDailyBrief-social/0.1 (+https://github.com/itsanewborn-GIT/SecDailyBrief)"


class ErreurReseau(RuntimeError):
    """Échec de transport (délai, connexion, réponse trop grande, redirection)."""


class RedirectionRefusee(ErreurReseau):
    """Le serveur a répondu par une redirection : refusée, aucun en-tête n'est renvoyé."""


class ReponseTropGrande(ErreurReseau):
    """La réponse dépasse le plafond : lue en flux, jamais chargée en entier."""


@dataclass(frozen=True)
class Reponse:
    """Statut HTTP et corps borné."""

    statut: int
    corps: bytes


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        raise RedirectionRefusee(f"redirection {code} refusée")


def _lire_borne(flux, plafond: int, delai: float) -> bytes:
    debut = time.monotonic()
    morceaux: list[bytes] = []
    total = 0
    while True:
        if time.monotonic() - debut > delai:
            raise ErreurReseau("délai total dépassé pendant la lecture de la réponse")
        bloc = flux.read(min(65536, plafond + 1 - total))
        if not bloc:
            break
        total += len(bloc)
        if total > plafond:
            raise ReponseTropGrande(f"réponse > {plafond} octets")
        morceaux.append(bloc)
    return b"".join(morceaux)


def requete(
    url: str,
    *,
    methode: str = "GET",
    corps: bytes | None = None,
    en_tetes: dict[str, str] | None = None,
    delai: float = DELAI_S,
    plafond: int = PLAFOND_REPONSE,
) -> Reponse:
    """Exécute une requête HTTPS bornée ; rend le statut et le corps (même pour 4xx/5xx)."""
    if not url.lower().startswith("https://"):
        raise ErreurReseau("seules les URL HTTPS sont acceptées")
    entetes = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if en_tetes:
        entetes.update(en_tetes)
    requete_http = urllib.request.Request(url, data=corps, method=methode, headers=entetes)
    ouvreur = urllib.request.build_opener(_SansRedirection())
    try:
        with ouvreur.open(requete_http, timeout=delai) as reponse:
            statut = int(getattr(reponse, "status", 200))
            donnees = _lire_borne(reponse, plafond, delai)
            return Reponse(statut, donnees)
    except urllib.error.HTTPError as exc:
        # 4xx/5xx : le corps nous intéresse (code d'erreur), mais borné et jamais recopié.
        try:
            donnees = _lire_borne(exc, plafond, delai)
        except ErreurReseau:
            donnees = b""
        finally:
            exc.close()
        return Reponse(int(exc.code), donnees)
    except ErreurReseau:
        raise
    except (OSError, socket.timeout, urllib.error.URLError) as exc:
        raise ErreurReseau(f"transport : {type(exc).__name__}") from exc
