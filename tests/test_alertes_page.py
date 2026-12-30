"""Alertes immédiates en tête du HTML du jour, puis le rapport complet à la même URL."""
from __future__ import annotations

import json
import re

import pytest

from secdailybrief_social import alertes, cli, lecture, page, pages


def _ecrire(dossier, alertes_a_ecrire):
    (dossier / "alertes_publiees.json").write_text(
        json.dumps({"version": 1, "alertes": alertes_a_ecrire}), encoding="utf-8")


def _entree(titre="CVE-2026-107811: nginxui nginx_ui", *, jour="2026-12-19",
            heure="17:18:00", type_alerte="cyber", lien="https://example.org/avis",
            resume=""):
    return {
        "id": "cve:CVE-2026-107811", "type": type_alerte,
        "publiee_le": f"{jour}T{heure}+01:00", "titre": titre,
        "resume": resume,
        "source": "VulnCheck KEV", "score": 14 if type_alerte == "cyber" else None,
        "gravite": "high", "cves": ["CVE-2026-107811"], "lien": lien,
        "autres": [{"source": "The Hacker News", "lien": "https://example.org/autre"}],
    }


def _rapport_html(dossier):
    (dossier / "archive" / "2026-12-19.html").write_text(
        "<html><body><h1>Rapport archivé complet</h1></body></html>", encoding="utf-8")


def test_lire_publiees_filtre_le_jour_trie_et_ecarte_les_formes_invalides(tmp_path):
    _ecrire(tmp_path, [
        _entree(heure="09:00:00", titre="Alerte ancienne"),
        _entree(heure="17:00:00", titre="Alerte récente"),
        _entree(jour="2026-12-18", titre="Autre jour"),
        {**_entree(), "publiee_le": "pas une date"},
        {**_entree(), "type": "inconnu"},
        {**_entree(heure="12:00:00", titre="Forme valide mais liens interdits"),
         "lien": "javascript:alert(1)", "cves": ["pas-un-cve"]},
        "pas un objet",
    ])

    items = alertes.lire_publiees(tmp_path, "2026-12-19")

    assert [a.titre for a in items] == ["Alerte récente", "Forme valide mais liens interdits",
                                       "Alerte ancienne"]
    assert items[0].score == 14 and items[0].gravite == "high"
    assert items[1].lien is None and items[1].cves == ()
    assert alertes.lire_publiees(tmp_path / "absent", "2026-12-19") == []


def test_lire_publiees_lit_un_resume_court_et_borne_les_abus(tmp_path):
    _ecrire(tmp_path, [
        {**_entree(), "resume": "  Un   résumé\n court.  "},
        {**_entree(heure="16:00:00"), "resume": "mot " * 200},
        {**_entree(heure="15:00:00"), "resume": ["pas", "un", "texte"]},
    ])
    items = alertes.lire_publiees(tmp_path, "2026-12-19")
    assert items[0].resume == "Un résumé court."
    assert len(items[1].resume) <= alertes.RESUME_ALERTE_MAX
    assert items[1].resume.endswith("…")
    assert items[2].resume == ""


def test_la_page_du_jour_montre_les_alertes_avant_le_rapport_complet(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    _ecrire(donnees_19, [_entree(titre="<script>alert(1)</script> alerte",
                                 lien="javascript:alert(1)",
                                 resume="<b>Résumé</b> & concis.")])
    items = alertes.lire_publiees(donnees_19, "2026-12-19")

    sortie = page.produire_page(
        journee, rapport_html="<h1>RAPPORT COMPLET</h1>", alertes=items)

    assert 'id="alertes-immediates"' in sortie
    assert "&lt;script&gt;alert(1)&lt;/script&gt; alerte" in sortie
    assert "<script>alert(1)</script>" not in sortie
    assert '<p class="resume-alerte">&lt;b&gt;Résumé&lt;/b&gt; &amp; concis.</p>' in sortie
    assert sortie.index("Immediate alert · 17:18") < sortie.index("Résumé") < sortie.index(
        'class="cves"')
    assert "Immediate alert · 17:18" in sortie
    assert "CVE-2026-107811" in sortie
    assert 'id="alerte-CVE-2026-107811"' in sortie
    assert "1 immediate alert(s) delivered today, latest at 17:18 (Europe/Brussels)" in sortie
    assert sortie.index('id="alertes-immediates"') < sortie.index('id="risks"')
    assert sortie.index('id="alertes-immediates"') < sortie.index('id="rapport-complet"')
    assert "RAPPORT COMPLET" in sortie


def test_sans_alerte_la_section_dit_explicitement_qu_il_n_y_en_a_pas(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    sortie = page.produire_page(journee, alertes=[])
    assert "Immediate alerts today" in sortie
    assert "No immediate alert has been sent today." in sortie


def test_avant_le_rapport_la_page_existe_deja_avec_les_alertes():
    sortie = page.produire_page_alertes("2026-12-19", [])
    assert "Cybersecurity alerts, 19 December 2026" in sortie
    assert "No immediate alert has been sent today." in sortie
    assert "will appear below on this same page" in sortie
    assert page.MARQUEUR_PAGE_ALERTES in sortie


def test_build_met_aussi_les_alertes_dans_la_page_quotidienne(tmp_path, donnees_19, capsys):
    _ecrire(donnees_19, [_entree(titre="Alerte immédiate visible")])
    _rapport_html(donnees_19)
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "build",
    ]
    assert cli.main(args) == 0
    sortie = (tmp_path / "site" / "social" / "2026-12-19.html").read_text(encoding="utf-8")
    assert "Alerte immédiate visible" in sortie
    assert sortie.index("Alerte immédiate visible") < sortie.index('id="rapport-complet"')


def test_le_passage_alertes_republie_la_page_meme_sans_nouvelle_alerte(
    tmp_path, donnees_19, monkeypatch, capsys
):
    _ecrire(donnees_19, [_entree(titre="Alerte publiée par le moteur")])
    _rapport_html(donnees_19)
    (donnees_19 / "alertes_envoyees.json").write_text(
        json.dumps(["https://old.example/article", "cve:CVE-2024-0000"]), encoding="utf-8")
    for nom in ("SECD_SOCIAL_BLUESKY_IDENTIFIER", "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
                "SECD_SOCIAL_X_TOKEN"):
        monkeypatch.delenv(nom, raising=False)
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "alertes", "--sans-page",
    ]

    assert cli.main(args) == 0
    sortie = (tmp_path / "site" / "social" / "2026-12-19.html").read_text(encoding="utf-8")
    assert "Alerte publiée par le moteur" in sortie
    assert 'id="rapport-complet"' in sortie
    capsys.readouterr()
    assert cli.main(args) == 0
    assert "Aucune nouvelle alerte." in capsys.readouterr().out


def test_alerte_avant_le_rapport_cree_une_page_alertes_seule(donnees_19, tmp_path, monkeypatch):
    # Le 20 n'a pas encore de rapport : la page doit pourtant exister pour le lien de partage.
    _ecrire(donnees_19, [_entree(jour="2026-12-20", titre="Alerte du matin")])
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "alertes", "--sans-page",
    ]
    assert cli.main(args) == 0
    sortie = (tmp_path / "site" / "social" / "2026-12-20.html").read_text(encoding="utf-8")
    assert "Alerte du matin" in sortie
    assert re.search(r"will appear below on this same page", sortie)


def test_une_date_invalide_ne_permet_pas_d_ecrire_hors_du_dossier_de_sortie(
    tmp_path, donnees_19, capsys
):
    cible = tmp_path / "victime-12-19.html"
    args = [
        "--donnees", str(donnees_19), "--date", str(tmp_path / "victime-12-19"),
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "alertes", "--sans-page",
    ]
    assert cli.main(args) == 2
    assert not cible.exists()
    assert "Date invalide" in capsys.readouterr().err


def test_un_echec_de_publication_pages_bloque_posts_et_memorisation(
    tmp_path, donnees_19, monkeypatch, capsys
):
    _rapport_html(donnees_19)
    (donnees_19 / "alertes_envoyees.json").write_text(
        json.dumps(["https://old.example/article", "cve:CVE-2024-0000"]), encoding="utf-8")
    (donnees_19 / "journal.log").write_text(
        "2026-12-19 17:18:00 INFO    major 14 [VulnCheck KEV] "
        "CVE-2026-107811: nginxui nginx_ui\n", encoding="utf-8")
    chemin_etat = tmp_path / "state" / "publications.json"
    chemin_etat.parent.mkdir(parents=True)
    chemin_etat.write_text(json.dumps(
        {"version": 1, "journees": {}, "alertes_vues": ["cve:CVE-2024-0000"]}), encoding="utf-8")
    avant = chemin_etat.read_text(encoding="utf-8")
    _ajouter = json.loads((donnees_19 / "alertes_envoyees.json").read_text(encoding="utf-8"))
    _ajouter.append("cve:CVE-2026-107811")
    (donnees_19 / "alertes_envoyees.json").write_text(json.dumps(_ajouter), encoding="utf-8")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)
    def page_en_echec(*args, **kwargs):
        raise pages.ErreurPages("boom")

    monkeypatch.setattr(cli.pages, "publier_page", page_en_echec)

    def interdit(**kwargs):  # pragma: no cover
        raise AssertionError("aucun post si la page n'est pas publiée")

    monkeypatch.setattr(cli.bluesky, "publier", interdit)
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(chemin_etat), "--sortie", str(tmp_path / "site"), "alertes",
    ]
    assert cli.main(args) == 1
    assert chemin_etat.read_text(encoding="utf-8") == avant
    assert "aucun post" in capsys.readouterr().err


def test_la_commande_pages_publie_sans_post_ni_etat(
    tmp_path, donnees_19, monkeypatch, capsys
):
    _ecrire(donnees_19, [_entree(jour="2026-12-20", titre="Alerte du matin")])
    chemin_etat = tmp_path / "state" / "publications.json"
    chemin_etat.parent.mkdir(parents=True)
    chemin_etat.write_text(json.dumps(
        {"version": 1, "journees": {}, "alertes_vues": ["cve:CVE-2024-0000"]}),
        encoding="utf-8")
    avant = chemin_etat.read_text(encoding="utf-8")
    pages_dir = tmp_path / "pages"
    (pages_dir / "social").mkdir(parents=True)
    (pages_dir / "social" / "2026-12-18.html").write_text(
        "<html>page deja publiee</html>\n", encoding="utf-8")
    appels = []

    def publier(sortie, jour, racine_pages):
        appels.append((sortie, jour, racine_pages))
        return "publiée"

    def interdit(*args, **kwargs):  # pragma: no cover - le mode pages ne doit rien poster
        raise AssertionError("aucun réseau social ne doit être utilisé")

    monkeypatch.setattr(cli.pages, "publier_page", publier)
    monkeypatch.setattr(cli, "_reseaux_configures", interdit)
    for client in (cli.bluesky, cli.x_api, cli.discord_api, cli.telegram):
        monkeypatch.setattr(client, "publier", interdit)
    for variable in (
        "SECD_SOCIAL_BLUESKY_IDENTIFIER", "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
        "SECD_SOCIAL_X_TOKEN", "SECD_SOCIAL_DISCORD_WEBHOOK",
        "SECD_SOCIAL_TELEGRAM_TOKEN", "SECD_SOCIAL_TELEGRAM_CHAT",
    ):
        monkeypatch.setenv(variable, "secret-de-test")

    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(chemin_etat), "--sortie", str(tmp_path / "site"),
        "--pages", str(pages_dir), "pages",
    ]
    assert cli.main(args) == 0

    assert appels == [(str(tmp_path / "site"), "2026-12-20", str(pages_dir))]
    sortie = (tmp_path / "site" / "social" / "2026-12-20.html").read_text(encoding="utf-8")
    assert "Alerte du matin" in sortie
    assert 'id="alerte-CVE-2026-107811"' in sortie
    assert 'id="rapport-complet"' in sortie
    index = (tmp_path / "site" / "social" / "index.html").read_text(encoding="utf-8")
    assert "./2026-12-20.html" in index
    assert "./2026-12-18.html" in index
    assert chemin_etat.read_text(encoding="utf-8") == avant
    assert not chemin_etat.with_name(chemin_etat.name + ".lock").exists()
    assert "Page GitHub Pages : publiée" in capsys.readouterr().out


def test_la_commande_pages_ne_cree_pas_de_page_sans_alerte_ni_rapport(
    tmp_path, donnees_19, monkeypatch, capsys
):
    def interdit(*args, **kwargs):  # pragma: no cover - rien ne doit être publié
        raise AssertionError("aucune page ne doit être publiée")

    monkeypatch.setattr(cli.pages, "publier_page", interdit)
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages",
    ]
    assert cli.main(args) == 0
    assert "page non créée" in capsys.readouterr().out
    assert not (tmp_path / "site").exists()


def test_la_commande_pages_refuse_une_date_invalide(
    tmp_path, donnees_19, monkeypatch, capsys
):
    def interdit(*args, **kwargs):  # pragma: no cover - la date est refusée avant
        raise AssertionError("publication interdite")

    monkeypatch.setattr(cli.pages, "publier_page", interdit)
    args = [
        "--donnees", str(donnees_19), "--date", "../victime",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages",
    ]
    assert cli.main(args) == 2
    assert "Date invalide" in capsys.readouterr().err
    assert not (tmp_path / "victime.html").exists()


def test_build_conserve_les_pages_deja_publiees_dans_l_index(tmp_path, donnees_19):
    pages_dir = tmp_path / "pages"
    (pages_dir / "social").mkdir(parents=True)
    (pages_dir / "social" / "2026-12-18.html").write_text(
        "<html>page deja publiee</html>\n", encoding="utf-8")
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(pages_dir), "build",
    ]
    assert cli.main(args) == 0
    index = (tmp_path / "site" / "social" / "index.html").read_text(encoding="utf-8")
    assert "./2026-12-19.html" in index
    assert "./2026-12-18.html" in index


def test_l_index_ignore_les_faux_noms_de_date(tmp_path, donnees_19):
    _ecrire(donnees_19, [_entree(jour="2026-12-20", titre="Alerte du matin")])
    dossier_local = tmp_path / "site" / "social"
    dossier_local.mkdir(parents=True)
    (dossier_local / "2026-00-01.html").write_text("<html>faux local</html>", encoding="utf-8")
    pages_dir = tmp_path / "pages"
    (pages_dir / "social").mkdir(parents=True)
    (pages_dir / "social" / "2026-99-01.html").write_text("<html>faux distant</html>", encoding="utf-8")
    (pages_dir / "social" / "abcd-ef-gh.html").write_text("<html>faux distant</html>", encoding="utf-8")
    (pages_dir / "social" / "2026-12-18.html").write_text(
        "<html>page valide</html>\n", encoding="utf-8")
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(pages_dir), "pages", "--sans-page",
    ]
    assert cli.main(args) == 0
    index = (tmp_path / "site" / "social" / "index.html").read_text(encoding="utf-8")
    assert "./2026-12-20.html" in index
    assert "./2026-12-18.html" in index
    for faux in ("2026-00-01", "2026-99-01", "abcd-ef-gh"):
        assert faux not in index


@pytest.mark.parametrize("avec_alerte", [True, False], ids=["avec-alerte", "sans-alerte"])
def test_un_rapport_illisible_conserve_une_page_complete_existante(
    donnees_19, tmp_path, avec_alerte
):
    if avec_alerte:
        _ecrire(donnees_19, [_entree()])
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages", "--sans-page",
    ]
    assert cli.main(args) == 0
    chemin = tmp_path / "site" / "social" / "2026-12-19.html"
    avant = chemin.read_text(encoding="utf-8")
    assert '<h2 id="risks">Risks to watch</h2>' in avant
    assert "<h2>Method</h2>" in avant
    assert "will appear below on this same page" not in avant

    (donnees_19 / "archive" / "2026-12-19.txt").unlink()

    assert cli.main(args) == 0
    assert chemin.read_text(encoding="utf-8") == avant


def test_la_page_complete_conservee_est_encore_publiee(
    donnees_19, tmp_path, monkeypatch
):
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"),
    ]
    assert cli.main([*args, "pages", "--sans-page"]) == 0
    chemin = tmp_path / "site" / "social" / "2026-12-19.html"
    avant = chemin.read_text(encoding="utf-8")
    (donnees_19 / "archive" / "2026-12-19.txt").unlink()
    (tmp_path / "pages" / "social").mkdir(parents=True)
    (tmp_path / "pages" / "social" / "2026-12-18.html").write_text(
        "<html>page distante</html>\n", encoding="utf-8")
    appels = []
    index_publies = []

    def publier(*arguments, **kwargs):
        appels.append(arguments)
        index_publies.append(
            (tmp_path / "site" / "social" / "index.html").read_text(encoding="utf-8"))
        return "publiée"

    monkeypatch.setattr(cli.pages, "publier_page", publier)
    assert cli.main([*args, "pages"]) == 0
    assert appels
    assert chemin.read_text(encoding="utf-8") == avant
    assert "./2026-12-18.html" in index_publies[0]
    assert "./2026-12-19.html" in index_publies[0]


def test_la_page_complete_reste_conservee_si_le_rapport_cite_le_texte_d_attente(
    donnees_19, tmp_path
):
    (donnees_19 / "archive" / "2026-12-19.html").write_text(
        "<html><body><p>The full daily report of the day will appear below "
        "on this same page</p></body></html>",
        encoding="utf-8",
    )
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages", "--sans-page",
    ]
    assert cli.main(args) == 0
    chemin = tmp_path / "site" / "social" / "2026-12-19.html"
    avant = chemin.read_text(encoding="utf-8")
    assert "will appear below on this same page" in avant

    (donnees_19 / "archive" / "2026-12-19.txt").unlink()

    assert cli.main(args) == 0
    assert chemin.read_text(encoding="utf-8") == avant


def test_est_page_alertes_distingue_alerte_complet_et_heritage():
    heritage = (
        '<!doctype html><html lang="en"><body>'
        '<p class="note">The full daily report of the day will appear below on this same page '
        "once it is published. Keep this link: it is updated in place.</p>"
        "</body></html>"
    )
    assert page.est_page_alertes(heritage)
    assert page.est_page_alertes(page.MARQUEUR_PAGE_ALERTES)
    assert not page.est_page_alertes(
        page.MARQUEUR_PAGE_ALERTES + '<h2 id="risks">Risks to watch</h2>'
    )
    assert not page.est_page_alertes(
        page.MARQUEUR_PAGE_ALERTES + "<h2>Method</h2>"
    )


def test_une_page_locale_non_utf8_ne_bloque_pas_la_commande(donnees_19, tmp_path):
    chemin = tmp_path / "site" / "social" / "2026-12-20.html"
    chemin.parent.mkdir(parents=True)
    chemin.write_bytes(b"\xff\xfe caf\xe9")
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages", "--sans-page",
    ]
    assert cli.main(args) == 0
    assert "Full report of the day" in chemin.read_text(encoding="utf-8")


def test_une_page_d_alerte_heritee_est_regeneree_avec_les_nouvelles_alertes(
    donnees_19, tmp_path
):
    heritage = (
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        "<title>Cybersecurity alerts</title>\n</head>\n<body>\n<main>\n"
        '<p class="note">No immediate alert has been sent today.</p>\n'
        '<section id="rapport-complet">\n<h2>Full report of the day</h2>\n'
        '<p class="note">The full daily report of the day will appear below on this same page '
        "once it is published. Keep this link: it is updated in place.</p>\n"
        "</section>\n</main>\n</body>\n</html>\n"
    )
    nouvelle = {
        **_entree(jour="2026-12-20", titre="Nouvelle alerte", heure="18:00:00"),
        "id": "cve:CVE-2026-999001",
        "cves": ["CVE-2026-999001"],
    }
    site = tmp_path / "site" / "social"
    site.mkdir(parents=True)
    (site / "2026-12-20.html").write_text(heritage, encoding="utf-8")
    _ecrire(donnees_19, [nouvelle])
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-20",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        "--pages", str(tmp_path / "pages"), "pages", "--sans-page",
    ]
    assert cli.main(args) == 0
    sortie = (site / "2026-12-20.html").read_text(encoding="utf-8")
    assert "Nouvelle alerte" in sortie
    assert page.MARQUEUR_PAGE_ALERTES in sortie
