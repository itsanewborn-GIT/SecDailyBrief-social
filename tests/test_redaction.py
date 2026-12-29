"""Rédaction (anglais) : limites X et Bluesky, noms courts, faits, dégradation maîtrisée."""

from __future__ import annotations

import pytest

from aide import candidat, journee
from secdailybrief_social import lecture, noms, redaction

EXEMPLE_VALIDE = "\n".join(
    [
        "Today: 92 critical alerts / 412. Infra risk:",
        "- Barracuda ESG: actively exploited, logs erasable (CVSS 9.8)",
        "- Mitel MiCollab/MiVoice: actively exploited (CVSS 9.9)",
        "- Langflow: automatable RCE",
        "Details: https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html",
        "Code: github.com/itsanewborn-GIT/SecDailyBrief",
    ]
)


def test_le_texte_x_du_19_decembre_est_en_anglais_et_tient_en_280(donnees_19):
    journee_ = lecture.charger_journee(donnees_19, "2026-12-19")
    composition = redaction.texte_x(journee_, redaction.url_page(journee_.date))
    assert composition.texte == EXEMPLE_VALIDE
    assert composition.poids == 253
    assert composition.limite == 280
    assert composition.nb_elements == 3
    assert composition.avec_cvss is True
    assert composition.variante == "complet"
    assert "Aujourd'hui" not in composition.texte and "Risque infra" not in composition.texte


def test_le_texte_bluesky_du_19_decembre_tient_en_300_caracteres(donnees_19):
    journee_ = lecture.charger_journee(donnees_19, "2026-12-19")
    composition = redaction.texte_bluesky(journee_, redaction.url_page(journee_.date))
    assert composition.poids <= 300
    assert composition.poids == 295
    assert composition.poids == redaction.longueur_bluesky(composition.texte)
    assert "CVSS" not in composition.texte
    assert composition.nb_elements == 3
    assert composition.avec_cvss is False
    assert "- Langflow: automatable RCE" in composition.texte
    assert "Today: 92 critical alerts / 412. Infra risk:" in composition.texte


def test_poids_x_dune_url_est_23_quel_que_soit_sa_longueur():
    assert redaction.poids_x("https://example.org/" + "a" * 100) == 23
    assert redaction.poids_x("https://example.org/") == 23


def test_poids_x_dune_url_nue_est_23():
    assert redaction.poids_x("github.com/itsanewborn-GIT/SecDailyBrief") == 23


def test_poids_x_des_caracteres():
    assert redaction.poids_x("abc") == 3
    assert redaction.poids_x("é") == 1
    assert redaction.poids_x("中") == 2
    assert redaction.poids_x("😀") == 2
    assert redaction.poids_x("CVSS 9.8") == len("CVSS 9.8")


def test_longueur_bluesky_dune_chaine_accentuee():
    assert redaction.longueur_bluesky("éàçù") == 4
    assert redaction.longueur_bluesky("a\u0301") == 1  # marque combinée : même graphème


@pytest.mark.parametrize(
    ("reseau", "mesure", "limite"),
    [
        ("x", redaction.poids_x, redaction.LIMITE_X),
        ("bluesky", redaction.longueur_bluesky, redaction.LIMITE_BLUESKY),
    ],
)
def test_mesure_limite_reseau_connue(reseau, mesure, limite):
    assert redaction.mesure_limite(reseau) == (mesure, limite)


def test_mesure_limite_reseau_inconnu():
    with pytest.raises(ValueError, match="réseau inconnu"):
        redaction.mesure_limite("mastodon")


def test_on_perd_le_cvss_avant_de_perdre_un_element():
    retenus = [
        candidat(nom="AlphaGlobex International Inc", exploitation_active=True,
                 cvss=9.8, rang=0),
        candidat(nom="BravoInitech Worldwide Group", exploitation_active=True,
                 cvss=9.8, rang=1),
        candidat(nom="CharlieUmbrella Holdings Ltd", exploitation_active=True,
                 cvss=9.8, rang=2),
    ]
    journee_ = journee(retenus=retenus)
    url = redaction.url_page("2026-12-19")
    avec = redaction._assembler(journee_, tuple(retenus), url, True)
    sans = redaction._assembler(journee_, tuple(retenus), url, False)
    assert redaction.poids_x(avec) > 280
    assert redaction.poids_x(sans) <= 280
    composition = redaction.texte_x(journee_, url)
    assert composition.nb_elements == 3
    assert composition.avec_cvss is False
    assert composition.texte == sans
    assert composition.poids <= 280


def test_on_retire_un_element_quand_meme_sans_cvss_ca_ne_tient_pas():
    retenus = [
        candidat(nom=("Produit " + "x" * 60 + f" {i}"), exploitation_active=True,
                 cvss=9.8, rang=i)
        for i in range(3)
    ]
    journee_ = journee(retenus=retenus)
    url = redaction.url_page("2026-12-19")
    composition = redaction.texte_x(journee_, url)
    assert composition.poids <= 280
    assert composition.nb_elements < 3
    assert "éléments" in composition.variante
    assert len(composition.texte.splitlines()) == 1 + composition.nb_elements + 2


def test_le_texte_tient_toujours_meme_sans_candidat():
    journee_ = journee(retenus=())
    composition = redaction.texte_x(journee_, redaction.url_page("2026-12-19"))
    assert composition.poids <= 280
    assert composition.nb_elements == 0
    assert "Today: 3 critical alerts / 10. Infra risk:" in composition.texte
    assert "Details: https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html" in composition.texte


@pytest.mark.parametrize(
    ("titre", "produit", "attendu"),
    [
        ("CVE-2026-146868: Mitel MiCollab and MiVoice", None, "Mitel MiCollab/MiVoice"),
        ("CVE-2026-146888: Mitel MiCollab", None, "Mitel MiCollab"),
        (
            "Barracuda email gateways are under attack again; this time, attackers can erase the logs",
            "barracuda email security gateway 300 firmware",
            "Barracuda ESG",
        ),
        ("FLOWWEAVER Langflow CVE-2026-9198 RCE Exploit", None, "Langflow"),
        ("CVE-2018-15957: Adobe ColdFusion", "adobe coldfusion", "Adobe ColdFusion"),
    ],
)
def test_noms_courts(titre, produit, attendu):
    assert noms.nom_court(titre, produit) == attendu


def test_qualifier_exploitation_active_et_cvss():
    c = candidat(exploitation_active=True, cvss=9.8)
    assert redaction.qualifier(c) == "actively exploited (CVSS 9.8)"
    assert redaction.qualifier(c, avec_cvss=False) == "actively exploited"


def test_qualifier_rce_automatisable_remplace_exploitation_active():
    c = candidat(
        titre="FLOWWEAVER Langflow CVE-2026-9198 RCE Exploit",
        nom="Langflow",
        exploitation_active=True,
        automatable=True,
    )
    assert redaction.qualifier(c) == "automatable RCE"


def test_qualifier_kev_seul_puis_ransomware():
    assert "KEV" in redaction.qualifier(candidat(kev=True))
    texte = redaction.qualifier(candidat(ransomware=True))
    assert "ransomware" in texte


def test_qualifier_reprend_les_faits_du_titre():
    c = candidat(
        titre="Barracuda email gateways are under attack again; this time, attackers can erase the logs",
        nom="Barracuda ESG",
        exploitation_active=True,
        cvss=9.8,
    )
    assert redaction.qualifier(c) == "actively exploited, logs erasable (CVSS 9.8)"


def test_qualifier_sans_aucun_signal_reste_honnete():
    assert redaction.qualifier(candidat()) == "critical flaw"


def test_qualifier_omet_un_cvss_inconnu():
    assert "CVSS" not in redaction.qualifier(candidat(exploitation_active=True))
