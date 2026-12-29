"""Erreurs des clients de publication, classées par ce qu'elles permettent de conclure.

- :class:`RefusDefinitif` : le serveur a répondu non (4xx, réponse malformée avant
  écriture) ; rien n'a été publié, on peut retenter.
- :class:`IssueIncertaine` : le délai a expiré, la connexion est tombée ou le serveur a
  répondu 5xx ; on ne sait pas. L'état passe à « incertain » et aucun renvoi aveugle
  n'a lieu.
"""

from __future__ import annotations


class ErreurSociale(RuntimeError):
    """Erreur de publication (message sans secret : jamais le jeton ni le mot de passe)."""


class RefusDefinitif(ErreurSociale):
    """Publication refusée avant toute écriture : rien n'a été envoyé."""


class IssueIncertaine(ErreurSociale):
    """La publication a peut-être eu lieu : état « incertain », pas de renvoi aveugle."""
