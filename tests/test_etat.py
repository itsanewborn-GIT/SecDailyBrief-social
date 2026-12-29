"""État d'idempotence : publication, reprise, refus, corruption."""

from __future__ import annotations

import json

import pytest

from secdailybrief_social import etat

TEXTE = "Aujourd'hui: 1 alerte critique / 2."
AUTRE = "Aujourd'hui: 1 alerte critique / 3."


def _publie(texte=TEXTE):
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "x", statut="publie", empreinte=etat.empreinte(texte), id="123")
    return e


def test_nouveau_jour_autorise_la_publication():
    assert etat.decider(etat.etat_vide(), "2026-12-19", "x", TEXTE).action == "publier"


def test_jour_publie_ne_repart_pas():
    decision = etat.decider(_publie(), "2026-12-19", "x", TEXTE)
    assert decision.action == "deja_publie"


def test_jour_publie_avec_un_autre_texte_ne_repart_pas_non_plus():
    decision = etat.decider(_publie(), "2026-12-19", "x", AUTRE)
    assert decision.action == "deja_publie"
    assert "autre texte" in decision.raison


def test_en_cours_interdit_le_renvoi_aveugle():
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "x", statut="en_cours", empreinte=etat.empreinte(TEXTE))
    assert etat.decider(e, "2026-12-19", "x", TEXTE).action == "refuser"


def test_incertain_interdit_le_renvoi_aveugle():
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "x", statut="incertain")
    decision = etat.decider(e, "2026-12-19", "x", TEXTE)
    assert decision.action == "refuser"
    assert "incertain" in decision.raison


def test_bluesky_accepte_la_reprise_idempotente():
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "bluesky", statut="incertain")
    assert etat.decider(e, "2026-12-19", "bluesky", TEXTE).action == "refuser"
    assert (
        etat.decider(
            e, "2026-12-19", "bluesky", TEXTE, reprise_idempotente=True
        ).action
        == "publier"
    )


@pytest.mark.parametrize("statut", ["brouillon", "echec"])
def test_brouillon_ou_echec_definitif_peut_etre_retente(statut):
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "x", statut=statut)
    assert etat.decider(e, "2026-12-19", "x", TEXTE).action == "publier"


def test_etat_absent_rend_un_etat_vide(tmp_path):
    assert etat.charger(tmp_path / "absent.json") == etat.etat_vide()


def test_etat_json_invalide_est_refuse(tmp_path):
    chemin = tmp_path / "etat.json"
    chemin.write_text("{pas du json", encoding="utf-8")
    with pytest.raises(etat.EtatIllisible):
        etat.charger(chemin)


def test_etat_version_inconnue_est_refuse(tmp_path):
    chemin = tmp_path / "etat.json"
    chemin.write_text(json.dumps({"version": 99, "journees": {}}), encoding="utf-8")
    with pytest.raises(etat.EtatIllisible):
        etat.charger(chemin)


def test_etat_statut_inconnu_est_refuse(tmp_path):
    chemin = tmp_path / "etat.json"
    chemin.write_text(
        json.dumps(
            {"version": 1, "journees": {"2026-12-19": {"x": {"statut": "envoye-peut-etre"}}}}
        ),
        encoding="utf-8",
    )
    with pytest.raises(etat.EtatIllisible):
        etat.charger(chemin)


def test_aller_retour_d_ecriture(tmp_path):
    chemin = tmp_path / "sous" / "etat.json"
    e = _publie()
    etat.enregistrer(chemin, e)
    relu = etat.charger(chemin)
    assert relu == e
    assert relu["journees"]["2026-12-19"]["x"]["statut"] == "publie"


def test_noter_horodate_et_conserve_les_champs(tmp_path):
    e = etat.etat_vide()
    etat.noter(e, "2026-12-19", "bluesky", statut="en_cours", empreinte="abc")
    assert e["journees"]["2026-12-19"]["bluesky"]["statut"] == "en_cours"
    assert e["journees"]["2026-12-19"]["bluesky"]["maj"].endswith("Z")


def test_les_reseaux_sont_independants():
    e = _publie()
    assert etat.decider(e, "2026-12-19", "bluesky", TEXTE).action == "publier"
    assert etat.decider(e, "2026-12-19", "x", TEXTE).action == "deja_publie"


def test_empreinte_change_avec_le_texte():
    assert etat.empreinte(TEXTE) != etat.empreinte(AUTRE)
    assert len(etat.empreinte(TEXTE)) == 64
