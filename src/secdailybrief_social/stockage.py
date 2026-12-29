"""Écriture atomique d'un fichier texte UTF-8 (données, page HTML, état)."""

from __future__ import annotations

import contextlib
import os
import tempfile
from pathlib import Path


def _fsync_dossier(dossier: Path) -> None:
    """Rend le renommage durable sur POSIX ; absent ou refusé sur Windows : sans effet."""
    try:
        descripteur = os.open(dossier, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descripteur)
    except OSError:
        pass
    finally:
        os.close(descripteur)


def ecrire_atomique(chemin: str | Path, contenu: str) -> None:
    """Écrit ``contenu`` dans un provisoire du même dossier puis ``os.replace``."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    descripteur, provisoire = tempfile.mkstemp(
        prefix=chemin.name + ".", suffix=".tmp", dir=chemin.parent
    )
    try:
        with os.fdopen(descripteur, "w", encoding="utf-8", newline="\n") as flux:
            flux.write(contenu)
            flux.flush()
            os.fsync(flux.fileno())
        os.replace(provisoire, chemin)
        _fsync_dossier(chemin.parent)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(provisoire)
        raise
