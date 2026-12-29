"""Verrou mono-instance autour de l'état de publication.

Deux exécutions simultanées (tâche planifiée + lancement manuel) ne doivent pas lire le
même état et publier deux fois. Le verrou est un fichier verrouillé par le système
(``msvcrt`` sous Windows, ``flock`` ailleurs), comme celui du moteur.
"""

from __future__ import annotations

import contextlib
import os
from pathlib import Path


class VerrouIndisponible(RuntimeError):
    """Une autre exécution tient le verrou de l'état."""


@contextlib.contextmanager
def verrou(chemin: str | Path):
    """Tient le verrou exclusif non bloquant de ``chemin`` pendant le bloc ``with``."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fichier = open(chemin, "a+b")  # noqa: SIM115 - ferme dans le finally ci-dessous
    try:
        fichier.seek(0, os.SEEK_END)
        if fichier.tell() == 0:
            fichier.write(b"\0")
            fichier.flush()
        if os.name == "nt":
            import msvcrt

            try:
                fichier.seek(0)
                msvcrt.locking(fichier.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise VerrouIndisponible(str(exc)) from exc
        else:
            import fcntl

            try:
                fcntl.flock(fichier.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise VerrouIndisponible(str(exc)) from exc
        try:
            yield
        finally:
            with contextlib.suppress(OSError):
                if os.name == "nt":
                    import msvcrt

                    fichier.seek(0)
                    msvcrt.locking(fichier.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fichier.fileno(), fcntl.LOCK_UN)
    finally:
        fichier.close()
