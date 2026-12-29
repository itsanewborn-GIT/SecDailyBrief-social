"""Verrou mono-instance et écriture atomique."""

from __future__ import annotations

import pytest

from secdailybrief_social.stockage import ecrire_atomique
from secdailybrief_social.verrou import VerrouIndisponible, verrou


def test_le_verrou_refuse_une_deuxieme_instance_puis_se_relache(tmp_path):
    chemin = tmp_path / "publications.json.lock"
    with verrou(chemin):
        with pytest.raises(VerrouIndisponible):
            with verrou(chemin):
                pass
    # Une fois le bloc quitté, le verrou est de nouveau disponible.
    with verrou(chemin):
        pass


def test_le_verrou_est_relache_apres_une_exception(tmp_path):
    chemin = tmp_path / "publications.json.lock"
    with pytest.raises(RuntimeError):
        with verrou(chemin):
            raise RuntimeError("panne")
    with verrou(chemin):
        pass


def test_ecriture_atomique_remplace_et_ne_laisse_pas_de_provisoire(tmp_path):
    chemin = tmp_path / "sous" / "etat.json"
    ecrire_atomique(chemin, "premier\n")
    assert chemin.read_text(encoding="utf-8") == "premier\n"
    ecrire_atomique(chemin, "deuxième\n")
    assert chemin.read_text(encoding="utf-8") == "deuxième\n"
    restes = [p.name for p in chemin.parent.iterdir() if p.name != "etat.json"]
    assert restes == []


def test_ecriture_atomique_cree_les_dossiers(tmp_path):
    chemin = tmp_path / "a" / "b" / "c.txt"
    ecrire_atomique(chemin, "contenu")
    assert chemin.read_text(encoding="utf-8") == "contenu"
