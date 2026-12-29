"""Point d'entrée : ``python -m secdailybrief_social``."""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
