"""Sélection : regroupement, classement, plafond, pondération infrastructure."""

from __future__ import annotations

from aide import candidat
from secdailybrief_social import lecture, selection


def test_le_19_decembre_retient_barracuda_mitel_langflow_dans_cet_ordre(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert [c.nom for c in journee.retenus] == [
        "Barracuda ESG",
        "Mitel MiCollab/MiVoice",
        "Langflow",
    ]


def test_mitel_est_fusionne_et_garde_le_cvss_le_plus_haut(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    mitel = next(c for c in journee.retenus if c.nom.startswith("Mitel"))
    assert mitel.cvss == 9.9
    assert set(mitel.cves) == {"CVE-2026-146868", "CVE-2026-146888"}
    assert mitel.kev is True
    assert mitel.exploitation_active is True
    assert sum(1 for c in journee.retenus if c.nom.startswith("Mitel")) == 1


def test_coldfusion_automatable_sans_exploitation_active_est_ecarte(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert "Adobe ColdFusion" not in [c.nom for c in journee.retenus]
    assert "Adobe ColdFusion" in [c.nom for c in journee.priorites]


def test_le_bonus_infrastructure_classe_devant_a_signaux_egaux():
    pare_feu = candidat(nom="Acme Firewall", exploitation_active=True, cvss=9.8)
    application = candidat(nom="Beta App", exploitation_active=True, cvss=9.8, rang=1)
    assert selection.est_infra(pare_feu) is True
    assert selection.est_infra(application) is False
    assert selection.score(pare_feu) == selection.score(application) + 18
    assert [c.nom for c in selection.retenir([application, pare_feu])] == [
        "Acme Firewall",
        "Beta App",
    ]


def test_le_plafond_est_de_trois():
    noms_distincts = ["AlphaGlobex", "BravoInitech", "CharlieUmbrella", "DeltaAcme", "EchoHooli"]
    candidats = [
        candidat(nom=nom, exploitation_active=True, cvss=9.9, rang=i)
        for i, nom in enumerate(noms_distincts)
    ]
    assert len(selection.retenir(candidats)) == 3


def test_deux_lignes_du_meme_produit_fusionnent_les_signaux():
    doux = candidat(nom="Acme Widget", cvss=7.0, kev=True, rang=0)
    fort = candidat(nom="Acme Widget", cvss=9.8, automatable=True, rang=1,
                    cves=("CVE-2024-0002",))
    retenus = selection.retenir([doux, fort])
    assert len(retenus) == 1
    fusion = retenus[0]
    assert fusion.cvss == 9.8
    assert fusion.kev is True
    assert fusion.automatable is True
    assert fusion.cves == ("CVE-2024-0002",)


def test_deux_produits_distincts_ne_fusionnent_pas():
    a = candidat(nom="Acme Widget", cvss=7.0)
    b = candidat(nom="Beta Widget", cvss=7.0)
    assert len(selection.retenir([a, b])) == 2


def test_sans_exploitation_active_le_score_classe_quand_meme():
    faible = candidat(nom="Produit faible", rang=0)
    fort = candidat(nom="Produit fort", automatable=True, cvss=9.8, rang=1)
    retenus = selection.retenir([faible, fort])
    assert [c.nom for c in retenus] == ["Produit fort", "Produit faible"]


def test_aucun_candidat_ne_rend_rien():
    assert selection.retenir([]) == ()
