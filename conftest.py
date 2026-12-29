"""Rend ``src`` importable sans installation et prépare les données de test du 19 décembre."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE / "src"))
sys.path.insert(0, str(RACINE / "tests"))

FIXTURES = RACINE / "tests" / "fixtures"


@pytest.fixture
def donnees_19(tmp_path: Path) -> Path:
    """Dossier de données minimal : l'archive du 19/12, ses CVE et le cache SSVC.

    Les valeurs sont celles du vrai ``D:\\SecDailyBrief-data`` du 19 décembre 2026,
    recopiées dans les fixtures ; aucun réseau n'est appelé.
    """
    base = tmp_path / "donnees"
    archive = base / "archive"
    archive.mkdir(parents=True)
    (archive / "2026-12-19.txt").write_text(
        (FIXTURES / "rapport-2026-12-19.txt").read_text(encoding="utf-8"), encoding="utf-8"
    )
    conn = sqlite3.connect(base / "stats.db")
    conn.executescript(
        """
        CREATE TABLE cves (
            cve TEXT PRIMARY KEY, vue_le TEXT NOT NULL, epss REAL, cvss REAL,
            kev INTEGER DEFAULT 0, ransomware INTEGER DEFAULT 0, produit TEXT
        );
        """
    )
    lignes = json.loads((FIXTURES / "cves-2026-12-19.json").read_text(encoding="utf-8"))
    conn.executemany(
        "INSERT INTO cves (cve, epss, cvss, kev, ransomware, produit, vue_le) "
        "VALUES (:cve, :epss, :cvss, :kev, :ransomware, :produit, :vue_le)",
        lignes,
    )
    conn.commit()
    conn.close()
    (base / "ssvc_cache.json").write_text(
        (FIXTURES / "ssvc-2026-12-19.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return base


@pytest.fixture(autouse=True)
def _sans_reseau_de_raccourcissement(monkeypatch):
    """Aucun test n'appelle is.gd ; les tests dédiés remplacent la fonction elle-même."""
    from secdailybrief_social import alertes

    alertes._LIENS_COURTS.clear()
    monkeypatch.setattr(alertes, "raccourcir_lien", lambda url: url)
    yield
    alertes._LIENS_COURTS.clear()
