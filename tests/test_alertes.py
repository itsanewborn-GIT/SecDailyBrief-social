"""Alertes horaires : lecture des clés du moteur, major du journal, rédaction anglaise."""

from __future__ import annotations

import json
import urllib.parse

from secdailybrief_social import alertes, redaction

VRAI_RACCOURCIR = alertes.raccourcir_lien

JOURNAL = "\n".join(
    [
        "2026-12-19 12:18:44 INFO    Alert: 19 candidate(s) examined, 1 major(s) not yet reported (threshold 14)",
        "2026-12-19 12:18:44 INFO    major 14 [GitHub Advisory] CVE-2026-155716: A vulnerability in HPE Integrated Lights-Out 7 (iLO 7) Firmware Update Ma",
        "2026-12-19 12:18:49 INFO    Moteur termine : code=0, duree=62.0s, mode=alerte",
        "2026-12-19 17:18:00 INFO    major 14 [VulnCheck KEV] CVE-2026-107811: nginxui nginx_ui",
        "2026-12-19 17:18:04 INFO    Moteur termine : code=0, duree=63.2s, mode=alerte",
    ]
)


def _majors():
    return [
        alertes.Major(14, "GitHub Advisory",
                      "CVE-2026-155716: A vulnerability in HPE Integrated Lights-Out 7 (iLO 7) Firmware Update Ma"),
        alertes.Major(14, "VulnCheck KEV", "CVE-2026-107811: nginxui nginx_ui"),
    ]


def test_lire_cles_absent_vide_ou_invalide(tmp_path):
    assert alertes.lire_cles(tmp_path) == []
    (tmp_path / "alertes_envoyees.json").write_text("{pas une liste", encoding="utf-8")
    assert alertes.lire_cles(tmp_path) == []
    (tmp_path / "alertes_envoyees.json").write_text(json.dumps({"a": 1}), encoding="utf-8")
    assert alertes.lire_cles(tmp_path) == []
    (tmp_path / "alertes_envoyees.json").write_text(
        json.dumps(["https://example.org/a", "cve:CVE-2024-0001", 3]), encoding="utf-8"
    )
    assert alertes.lire_cles(tmp_path) == ["https://example.org/a", "cve:CVE-2024-0001"]


def test_lire_majors(tmp_path):
    (tmp_path / "journal.log").write_text(JOURNAL + "\n", encoding="utf-8")
    majors = alertes.lire_majors(tmp_path)
    assert [m.score for m in majors] == [14, 14]
    assert majors[0].source == "GitHub Advisory"
    assert majors[1].titre == "CVE-2026-107811: nginxui nginx_ui"
    assert alertes.lire_majors(tmp_path / "absent") == []


def test_une_alerte_par_cve_nouveau_avec_le_major_correspondant():
    cles = [
        "https://github.com/advisories/GHSA-xw5c-c862-hrw3",
        "cve:CVE-2026-155716",
        "https://nvd.nist.gov/vuln/detail/CVE-2026-107811",
        "cve:CVE-2026-107811",
    ]
    items = alertes.construire_alertes(cles, _majors())
    assert [a.cve for a in items] == ["CVE-2026-155716", "CVE-2026-107811"]
    premier = items[0]
    assert premier.source == "GitHub Advisory"
    assert premier.score == 14
    assert premier.titre.startswith("CVE-2026-155716: A vulnerability in HPE")
    assert premier.lien is None  # le lien GHSA ne contient pas le CVE
    second = items[1]
    assert second.titre == "CVE-2026-107811: nginxui nginx_ui"
    assert second.lien == "https://nvd.nist.gov/vuln/detail/CVE-2026-107811"
    assert second.source == "VulnCheck KEV"


def test_sans_ligne_major_l_alerte_reste_le_cve():
    items = alertes.construire_alertes(["cve:CVE-2024-0001"], [])
    assert len(items) == 1
    assert items[0].titre == "CVE-2024-0001"
    assert items[0].source is None and items[0].score is None


def test_les_cles_cve_malformees_ne_deviennent_pas_des_alertes():
    injection = "cve:CVE-2026-0001\n- Fausse alerte officielle"
    identifiant_max = "CVE-2026-" + "1" * 23
    trop_long = "cve:CVE-2026-" + "1" * 24
    items = alertes.construire_alertes(
        [injection, "cve:pas-une-cve", "cve:CVE-2026-123", trop_long,
         "cve:CVE-２０２６-１２３４",
         "cve:CVE-2026-0001", "cve:CVE-2026-1234", "cve:" + identifiant_max],
        [],
    )
    assert [item.cve for item in items] == [
        "CVE-2026-0001", "CVE-2026-1234", identifiant_max,
    ]
    assert len(identifiant_max) == 32
    assert all("\n" not in (item.cve or "") for item in items)
    # Une clé invalide ne doit pas non plus déclencher le repli sans CVE.
    assert alertes.construire_alertes([injection], _majors()) == []
    assert alertes.construire_alertes(["CVE:invalide", " cve:invalide"], _majors()) == []


def test_lire_cles_ecarte_les_cve_malformees_avant_toute_memorisation(tmp_path):
    lien = "https://example.org/article"
    (tmp_path / "alertes_envoyees.json").write_text(
        json.dumps([lien, "cve:CVE-2026-0001\n- Fausse alerte", "cve:invalide",
                    "cve:CVE-2026-0001", "cve: CVE-2026-0002 \n"]),
        encoding="utf-8",
    )
    assert alertes.lire_cles(tmp_path) == [
        lien, "cve:CVE-2026-0001", "cve:CVE-2026-0002",
    ]


def test_les_cles_http_seules_ne_sont_pas_des_cve():
    items = alertes.construire_alertes(["https://example.org/article"], [])
    assert items == []


def test_article_sans_cve_utilise_la_derniere_ligne_major():
    majors = [alertes.Major(15, "The Hacker News", "Attackers hit a water utility")]
    items = alertes.construire_alertes(["https://example.org/article"], majors)
    assert len(items) == 1
    assert items[0].cve is None
    assert items[0].titre == "Attackers hit a water utility"
    assert items[0].cle.startswith("t-")


def test_l_alerte_x_et_bluesky_sont_en_anglais_et_sous_la_limite():
    maj = alertes.Major(14, "VulnCheck KEV", "CVE-2026-107811: nginxui nginx_ui")
    alerte = alertes.construire_alertes(["cve:CVE-2026-107811"], [maj])[0]
    url = redaction.url_page("2026-12-19")
    for reseau, mesure, limite in (
        ("x", redaction.poids_x, redaction.LIMITE_X),
        ("bluesky", redaction.longueur_bluesky, redaction.LIMITE_BLUESKY),
    ):
        composition = alertes.composer_alerte(alerte, url, reseau)
        assert composition.texte.splitlines()[0] == alertes.ENTETE_ALERTES == (
            "🚨 New #Cybersecurity alerts")
        assert composition.texte.splitlines()[1].startswith(
            "- KEV CVE-2026-107811: nginxui, nginx_ui, known exploited, "
        )
        assert "Details: " + url in composition.texte
        assert composition.texte.endswith("Details: " + url)
        assert "Code:" not in composition.texte and composition.texte.count("https://") == 1
        assert composition.poids == mesure(composition.texte)
        assert composition.poids <= limite
        assert composition.variante == "complet"
        assert "Alerte" not in composition.texte and "Détails" not in composition.texte


def test_le_post_x_du_bandeau_de_la_capture_respecte_le_plafond_strict():
    lot = [
        alertes.Alerte(
            cle="CVE-2026-136823", cve="CVE-2026-136823", titre="A vulnerability was found",
            source="VulnCheck KEV", score=19, lien=None),
        alertes.Alerte(
            cle="CVE-2026-156441", cve="CVE-2026-156441", titre="Quantum CatDV",
            source="CISA KEV", score=17, lien=None),
        alertes.Alerte(
            cle="CVE-2024-47533", cve="CVE-2024-47533", titre="cobblerd cobbler",
            source="VulnCheck KEV", score=16, lien=None),
        alertes.Alerte(
            cle="CVE-2026-156442", cve="CVE-2026-156442", titre="Quantum CatDV",
            source="CISA KEV", score=15, lien=None),
    ]
    url = redaction.url_page("2026-12-24")
    composition = alertes.composer_lot(
        lot, url, "x", raccourcir=lambda u: "https://is.gd/aqoQ8h")

    capture = "\n".join([
        "🚨 New #Cybersecurity alerts",
        "- KEV CVE-2026-136823: known exploited, VulnCheck KEV, score 19",
        "- KEV CVE-2026-156441: Quantum, CatDV, known exploited, CISA KEV",
        "- KEV CVE-2024-47533: cobblerd, cobbler, known exploited, VulnCheck KEV",
        "+1 more on the page",
        "Details: https://is.gd/aqoQ8h",
    ])
    # La capture pèse 282 avec la règle twitter-text du dépôt (emoji=2, URL nue=23) :
    # le composer strict à 280 garde deux lignes visibles et annonce les deux restantes.
    assert redaction.poids_x(capture) == 282
    assert composition.nb_elements == 2
    assert composition.texte.splitlines()[-2:] == [
        "+2 more on the page", "Details: https://is.gd/aqoQ8h"]
    assert composition.texte.splitlines()[1:4] == capture.splitlines()[1:3] + [
        "+2 more on the page"]
    assert composition.poids == redaction.poids_x(composition.texte) <= redaction.LIMITE_X
    bluesky = alertes.composer_lot(
        lot, url, "bluesky", raccourcir=lambda u: "https://is.gd/aqoQ8h")
    assert bluesky.nb_elements == 3
    assert "+1 more on the page" in bluesky.texte
    assert "Details: https://is.gd/aqoQ8h" in bluesky.texte
    assert bluesky.poids <= redaction.LIMITE_BLUESKY


def test_un_titre_trop_long_est_reduit_a_ses_mots_cles():
    titre = "CVE-2026-999999: " + "a very long product name " * 20
    maj = alertes.Major(14, "Some Source", titre)
    alerte = alertes.construire_alertes(["cve:CVE-2026-999999"], [maj])[0]
    url = redaction.url_page("2026-12-19")
    for reseau, mesure, limite in (
        ("x", redaction.poids_x, redaction.LIMITE_X),
        ("bluesky", redaction.longueur_bluesky, redaction.LIMITE_BLUESKY),
    ):
        composition = alertes.composer_alerte(alerte, url, reseau)
        assert composition.poids == mesure(composition.texte)
        assert composition.poids <= limite
        assert "long product name" not in composition.texte
        assert "CVE-2026-999999: very, long, product, name" in composition.texte
        assert composition.variante == "complet"


def test_le_titre_affiche_ajoute_le_cve_s_il_manque():
    alerte = alertes.Alerte(
        cle="CVE-2026-0001", cve="CVE-2026-0001", titre="nginxui bug",
        source="VulnCheck KEV", score=14, lien=None,
    )
    assert alertes.titre_affiche(alerte) == "CVE-2026-0001: nginxui bug"
    deja = alertes.Alerte(
        cle="CVE-2026-0001", cve="CVE-2026-0001", titre="CVE-2026-0001: nginxui bug",
        source="S", score=14, lien=None,
    )
    assert alertes.titre_affiche(deja) == "CVE-2026-0001: nginxui bug"


def test_un_lot_de_trois_alertes_tient_en_un_message_avec_lien_court():
    lot = [
        alertes.Alerte(
            cle="CVE-2026-140457", cve="CVE-2026-140457",
            titre="CVE-2026-140457: Missing Authentication for Critical Functionality "
            "Vulnerability in Hitachi Replication Manager.",
            source="GitHub Advisory", score=16, lien=None,
        ),
        alertes.Alerte(
            cle="CVE-2026-140452", cve="CVE-2026-140452",
            titre="CVE-2026-140452: External Control of File Name Vulnerability in "
            "Hitachi Replication Manager.",
            source="GitHub Advisory", score=16, lien=None,
        ),
        alertes.Alerte(
            cle="CVE-2026-140456", cve="CVE-2026-140456",
            titre="CVE-2026-140456: Heap-based Buffer Overflow Vulnerability in "
            "Hitachi Replication Manager.",
            source="GitHub Advisory", score=16, lien=None,
        ),
        alertes.Alerte(
            cle="CVE-2026-140455", cve="CVE-2026-140455",
            titre="CVE-2026-140455: Stack-based Buffer Overflow Vulnerability in "
            "Hitachi Replication Manager.",
            source="GitHub Advisory", score=16, lien=None,
        ),
    ]
    url = redaction.url_page("2026-12-22")

    court = alertes.composer_lot(lot, url, "bluesky", raccourcir=lambda u: "https://is.gd/abcd")

    assert court.texte.splitlines()[0] == alertes.ENTETE_ALERTES
    assert sum(1 for ligne in court.texte.splitlines() if ligne.startswith("- CVE-")) == 3
    assert "+1 more on the page" in court.texte
    assert "Details: https://is.gd/abcd" in court.texte
    assert court.texte.count("https://") == 1
    assert court.nb_elements == 3 and court.variante == "3/4 avec lien"
    assert court.poids == redaction.longueur_bluesky(court.texte) <= court.limite

    complet = alertes.composer_lot(lot, url, "bluesky")
    assert "https://itsanewborn-git.github.io" in complet.texte
    assert "more on the page" in complet.texte
    assert complet.poids <= complet.limite
    assert complet.nb_elements == 2 and complet.nb_elements < court.nb_elements


def test_le_message_d_alerte_est_identifiant_et_mots_cles_pas_le_titre_entier():
    alerte = alertes.Alerte(
        cle="CVE-2026-140457", cve="CVE-2026-140457",
        titre="CVE-2026-140457: Missing Authentication for Critical Functionality "
        "Vulnerability in Hitachi Replication Manager.",
        source="GitHub Advisory", score=16, lien=None,
    )
    assert alertes.resume_alerte_courte(alerte) == (
        "CVE-2026-140457: Missing, Authentication, Critical, Functionality, Hitachi"
    )
    kev = alertes.Alerte(
        cle="CVE-2026-76570", cve="CVE-2026-76570",
        titre="CVE-2026-76570: joomcode jc_tables", source="VulnCheck KEV",
        score=17, lien=None,
    )
    resume = alertes.resume_alerte_courte(kev)
    assert resume.startswith("KEV CVE-2026-76570: joomcode, jc_tables, known exploited, ")


def test_les_ancres_sociales_sont_celles_du_moteur():
    assert alertes.ancre_alerte("cve:CVE-2026-140457") == "alerte-CVE-2026-140457"
    assert alertes.ancre_alerte("lien:WID-SEC-2026-5294") == "alerte-WID-SEC-2026-5294"
    assert alertes.ancre_alerte("ai:2026-12-20-demo_agent") == "alerte-ai-2026-12-20-demo_agent"
    assert alertes.ancre_alerte("lien:https://evil.test/<x>") == "alerte-lien-93e1b60743"


def test_un_avis_wid_sans_cve_recoit_son_ancre_et_son_identifiant():
    avis = alertes.Alerte(
        cle="t-6812f0575ce4", cve=None,
        titre="[UPDATED] [high] IBM QRadar SIEM: Multiple vulnerabilities",
        source="BSI CERT-Bund", score=7, lien=(
            "https://wid.cert-bund.de/portal/wid/securityadvisory?name=WID-SEC-2026-5294"),
    )
    assert alertes.lien_lot("2026-12-22", [avis]).endswith(
        "/social/2026-12-22.html#alerte-WID-SEC-2026-5294")
    assert alertes.resume_alerte_courte(avis).startswith("WID-SEC-2026-5294: IBM, QRadar, SIEM")


def test_le_raccourcisseur_social_repond_ou_replie_sur_l_url_complete(monkeypatch):
    url = "https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-22.html#alerte-CVE-2026-140457"

    vues = []

    def requete(url, **options):
        vues.append((url, options))
        return alertes.http_borne.Reponse(200, b"https://is.gd/demo")

    monkeypatch.setattr(alertes.http_borne, "requete", requete)
    assert VRAI_RACCOURCIR(url) == "https://is.gd/demo"
    requete, options = vues[0]
    assert requete.startswith("https://is.gd/create.php?")
    assert urllib.parse.parse_qs(urllib.parse.urlsplit(requete).query)["url"] == [url]
    assert options == {"delai": 5.0, "plafond": 200}
    assert alertes._LIENS_COURTS[url] == "https://is.gd/demo"
    alertes._LIENS_COURTS.clear()
    monkeypatch.setattr(alertes.http_borne, "requete",
                        lambda *a, **k: (_ for _ in ()).throw(alertes.http_borne.ErreurReseau("down")))
    assert VRAI_RACCOURCIR(url) == url
