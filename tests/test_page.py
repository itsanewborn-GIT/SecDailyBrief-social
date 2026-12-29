"""Page HTML (anglais) : autonome, balises de partage, échappement, contenu du 19 décembre."""

from __future__ import annotations

from aide import candidat, journee
from secdailybrief_social import lecture, page, redaction


def test_date_en_anglais():
    assert page.date_en("2026-12-19") == "19 December 2026"
    assert page.date_en("2027-01-01") == "1 January 2027"


def test_la_page_du_19_decembre_est_en_anglais_avec_faits_sources_methode_et_depot(donnees_19):
    journee_ = lecture.charger_journee(donnees_19, "2026-12-19")
    url = redaction.url_page(journee_.date)
    sortie = page.produire_page(journee_, url)

    assert '<html lang="en">' in sortie
    assert '<meta property="og:locale" content="en_US">' in sortie
    assert '<meta property="og:title"' in sortie
    assert f'<meta property="og:url" content="{url}">' in sortie
    assert '<meta name="twitter:card" content="summary">' in sortie
    assert f'<link rel="canonical" href="{url}">' in sortie
    assert "Barracuda ESG" in sortie
    assert "Mitel MiCollab/MiVoice" in sortie
    assert "Langflow" in sortie
    assert "Adobe ColdFusion" in sortie  # toutes les priorités, même écartées
    assert "Method" in sortie
    assert 'id="method"' in sortie
    assert "Risks to watch" in sortie
    assert "All priorities in today's report" in sortie
    assert "https://github.com/itsanewborn-GIT/SecDailyBrief" in sortie
    assert "https://nvd.nist.gov/vuln/detail/CVE-2026-146868" in sortie
    assert "https://www.csoonline.com/" in sortie
    assert "92 critical alerts" in sortie
    assert "412" in sortie
    assert "CVSS 9.8" in sortie
    assert "Actively exploited (SSVC)" in sortie
    assert "Actively exploited" not in sortie or "exploitation active" not in sortie
    assert "Aujourd'hui" not in sortie and "Méthode" not in sortie


def test_la_page_est_autonome_sans_script_ni_ressource_externe(donnees_19):
    journee_ = lecture.charger_journee(donnees_19, "2026-12-19")
    sortie = page.produire_page(journee_)
    assert "<script" not in sortie.lower()
    assert 'rel="stylesheet"' not in sortie
    assert "<img" not in sortie.lower()
    assert " src=" not in sortie.lower()
    assert "<style>" in sortie and "</style>" in sortie


def test_un_titre_hostile_est_echappe():
    hostile = candidat(
        titre="<script>alert(1)</script>",
        nom='<b onmouseover="x">Nom</b>',
        exploitation_active=True,
        cves=("CVE-2024-0001",),
        lien="javascript:alert(1)",
    )
    sortie = page.produire_page(journee(retenus=[hostile]))
    assert "<script>alert(1)</script>" not in sortie
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in sortie
    assert 'href="javascript:' not in sortie
    assert "<b onmouseover" not in sortie
    assert "&lt;b onmouseover" in sortie


def test_description_de_partage():
    j = journee(
        retenus=[candidat(nom="Alpha"), candidat(nom="Beta")],
        critiques=92,
        total=412,
    )
    description = page.description_partage(j)
    assert description.startswith("92 critical alerts out of 412 on 19 December 2026.")
    assert "Alpha, Beta" in description


def test_index_des_pages():
    sortie = page.produire_index(["2026-12-19", "2026-12-18", "2026-12-19"])
    assert sortie.count('href="./2026-12-19.html"') == 1
    assert sortie.index("2026-12-19.html") < sortie.index("2026-12-18.html")
    assert "19 December 2026" in sortie
    assert "<!doctype html>" in sortie
    assert '<html lang="en">' in sortie


def test_index_vide():
    sortie = page.produire_index([])
    assert "No pages yet." in sortie
