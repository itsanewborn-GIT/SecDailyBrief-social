"""Lecture du rapport du 19 décembre : compteurs, faits, cas limites."""

from __future__ import annotations

import re
import shutil
import sqlite3
import sys

import pytest

from secdailybrief_social import cli, lecture


def test_compteurs_du_19_decembre(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert (journee.total, journee.critiques, journee.importants, journee.cves) == (
        412,
        92,
        151,
        205,
    )
    assert len(journee.priorites) == 5


def test_les_faits_du_barracuda_viennent_du_rapport(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    barracuda = journee.priorites[0]
    assert barracuda.nom == "Barracuda ESG"
    assert barracuda.cvss == 9.8
    assert barracuda.epss == pytest.approx(0.77)
    assert barracuda.sources == 5
    assert barracuda.exploitation_active is True
    assert barracuda.automatable is False
    assert barracuda.cves == ("CVE-2026-111560",)
    assert barracuda.ttps == ("T1566",)
    assert barracuda.lien.startswith("https://www.csoonline.com/")


def test_les_faits_de_langflow(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    langflow = journee.priorites[1]
    assert langflow.nom == "Langflow"
    assert langflow.exploitation_active is True
    assert langflow.automatable is True
    assert langflow.cvss is None
    assert langflow.epss == pytest.approx(0.71)
    assert langflow.sources is None
    assert langflow.kev is True
    assert langflow.cves == ("CVE-2026-9198",)
    assert langflow.ttps == ("T1190",)


def test_les_deux_lignes_mitel_et_coldfusion(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    mitel_90, mitel_99, coldfusion = journee.priorites[2:]
    assert mitel_90.nom == "Mitel MiCollab"
    assert mitel_90.cvss == 9.0
    assert mitel_99.nom == "Mitel MiCollab/MiVoice"
    assert mitel_99.cvss == 9.9
    assert mitel_99.kev is True
    assert coldfusion.nom == "Adobe ColdFusion"
    assert coldfusion.exploitation_active is False
    assert coldfusion.automatable is True
    assert coldfusion.cvss == 9.8


@pytest.mark.parametrize(
    ("colonne", "valeur"),
    [("cvss", float("inf")), ("epss", float("-inf"))],
)
def test_score_non_fini_de_stats_db_est_ignore(donnees_19, colonne, valeur):
    with sqlite3.connect(donnees_19 / "stats.db") as conn:
        conn.execute(
            f"UPDATE cves SET {colonne} = ? WHERE cve = ?",
            (valeur, "CVE-2026-111560"),
        )
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    rapport = re.sub(r"EPSS 77 %.*?5 sources", "5 sources", rapport, count=1)
    chemin.write_text(rapport, encoding="utf-8")

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert all(
        re.search(r"\b(?:nan|-?inf)\b", composition.texte.lower()) is None
        for composition in compositions.values()
    )
    barracuda = next(candidat for candidat in journee.priorites if candidat.nom == "Barracuda ESG")
    assert getattr(barracuda, colonne) is None


def test_cvss_trop_grand_du_rapport_est_ignore(donnees_19):
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    chemin.write_text(rapport.replace("CVSS 9.8", f"CVSS {'9' * 400}", 1), encoding="utf-8")

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert all(
        re.search(r"\b(?:nan|-?inf)\b", composition.texte.lower()) is None
        for composition in compositions.values()
    )
    barracuda = journee.priorites[0]
    assert barracuda.nom == "Barracuda ESG"
    assert barracuda.cvss == 7.2


def test_epss_trop_grand_du_rapport_est_ignore(donnees_19):
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    chemin.write_text(
        rapport.replace("EPSS 77 %", f"EPSS {'9' * 400} %", 1), encoding="utf-8"
    )

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert all(
        re.search(r"\b(?:nan|-?inf)\b", composition.texte.lower()) is None
        for composition in compositions.values()
    )
    barracuda = journee.priorites[0]
    assert barracuda.nom == "Barracuda ESG"
    assert barracuda.epss == 0.66465


def test_epss_trop_grand_valeur_erreur(donnees_19):
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    chemin.write_text(
        rapport.replace("EPSS 77 %", f"EPSS {'9' * 5000} %", 1), encoding="utf-8"
    )
    ancienne_limite = sys.get_int_max_str_digits()
    sys.set_int_max_str_digits(4300)
    try:
        journee = lecture.charger_journee(donnees_19, "2026-12-19")
    finally:
        sys.set_int_max_str_digits(ancienne_limite)
    barracuda = journee.priorites[0]
    assert barracuda.nom == "Barracuda ESG"
    assert barracuda.epss == 0.66465


def test_sources_trop_grandes_du_rapport_sont_ignorees(donnees_19):
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    chemin.write_text(
        rapport.replace("5 sources", f"{'9' * 5000} sources", 1), encoding="utf-8"
    )

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    barracuda = journee.priorites[0]
    assert barracuda.nom == "Barracuda ESG"
    assert barracuda.sources is None


def test_compteur_en_tete_trop_grand_est_illisible(donnees_19):
    chemin = donnees_19 / "archive" / "2026-12-19.txt"
    rapport = chemin.read_text(encoding="utf-8")
    chemin.write_text(
        rapport.replace("412 item(s)", f"{'9' * 5000} item(s)", 1), encoding="utf-8"
    )

    with pytest.raises(lecture.JourneeIllisible, match="compteur illisible"):
        lecture.charger_journee(donnees_19, "2026-12-19")


def test_un_titre_avec_crochets_nest_pas_pris_pour_des_metriques():
    texte = (
        "##### TOP PRIORITIES TODAY #####\n"
        "- 🔴 Foo Bar [Beta]\n"
        "  https://example.org/a\n"
        "##### STILL RELEVANT #####\n"
    )
    priorites = lecture.lire_priorites(texte)
    assert len(priorites) == 1
    assert priorites[0].titre == "Foo Bar [Beta]"
    assert priorites[0].metriques == ""


def test_une_priorite_sans_metrique_rend_des_champs_vides():
    texte = (
        "##### TOP PRIORITIES TODAY #####\n"
        "- 🔴 CVE-2024-1234: Acme Widget\n"
        "  https://example.org/x\n"
        "  NVD: https://nvd.nist.gov/vuln/detail/CVE-2024-1234\n"
    )
    priorites = lecture.lire_priorites(texte)
    assert priorites[0].titre == "CVE-2024-1234: Acme Widget"
    assert priorites[0].metriques == ""
    assert priorites[0].lignes == (
        "https://example.org/x",
        "NVD: https://nvd.nist.gov/vuln/detail/CVE-2024-1234",
    )


def test_analyser_metriques():
    m = lecture.analyser_metriques("adobe coldfusion · EPSS 28 % · CVSS 9.8 · 4 sources")
    assert m == {
        "produit": "adobe coldfusion",
        "cvss": 9.8,
        "epss": 0.28,
        "sources": 4,
    }
    seau = lecture.analyser_metriques("EPSS <1 % · CVSS 9.0")
    assert seau["epss"] == 0.0 and seau["cvss"] == 9.0 and seau["produit"] is None


def test_section_absente_donne_une_journee_sans_candidat(donnees_19):
    (donnees_19 / "archive" / "2026-12-19.txt").write_text(
        "412 item(s) over 27 h · critical: 92 · important: 151 · 205 CVE\n",
        encoding="utf-8",
    )
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.priorites == ()
    assert journee.retenus == ()


def test_un_rapport_sans_compteurs_est_refuse(donnees_19):
    (donnees_19 / "archive" / "2026-12-19.txt").write_text(
        "ceci n'est pas un rapport\n", encoding="utf-8"
    )
    with pytest.raises(lecture.JourneeIllisible):
        lecture.charger_journee(donnees_19, "2026-12-19")


def test_rapport_absent_leve(donnees_19):
    with pytest.raises(lecture.JourneeIllisible):
        lecture.charger_journee(donnees_19, "2026-12-20")


@pytest.mark.parametrize("jour", ["../2026-12-19", "2026-13-40", "2026-12-19/..", "", "20261219"])
def test_date_invalide_refusee(donnees_19, jour):
    with pytest.raises(lecture.JourneeIllisible):
        lecture.charger_journee(donnees_19, jour)


def test_sans_cache_ni_base_le_rapport_se_lit_encore(donnees_19, tmp_path):
    base = tmp_path / "nu"
    (base / "archive").mkdir(parents=True)
    shutil.copy2(
        donnees_19 / "archive" / "2026-12-19.txt", base / "archive" / "2026-12-19.txt"
    )
    journee = lecture.charger_journee(base, "2026-12-19")
    assert len(journee.priorites) == 5
    assert journee.priorites[0].exploitation_active is True
    assert journee.priorites[0].kev is False  # inconnu sans la base : pas inventé


def test_ssvc_illisible_ne_casse_pas_la_lecture(donnees_19):
    (donnees_19 / "ssvc_cache.json").write_text("{pas du json", encoding="utf-8")
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.priorites[0].exploitation_active is True  # le badge SSVC:active suffit
