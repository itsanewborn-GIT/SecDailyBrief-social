"""CLI alertes et quotidien : amorçage, nouvelles alertes, idempotence, dry-run."""

from __future__ import annotations

import json

import pytest

from secdailybrief_social import bluesky, cli, x_api
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif

MAJOR_NGINX = (
    "2026-12-19 17:18:00 INFO    major 14 [VulnCheck KEV] "
    "CVE-2026-107811: nginxui nginx_ui\n"
)
CLES_INITIALES = ["https://old.example/article", "cve:CVE-2024-0000"]
CLE_A = "alerte-2026-12-19-CVE-2026-200001"
CLE_B = "alerte-2026-12-19-CVE-2026-200002"
CLE_C = "alerte-2026-12-19-CVE-2026-200003"


def _preparer(donnees_19):
    (donnees_19 / "alertes_envoyees.json").write_text(
        json.dumps(CLES_INITIALES), encoding="utf-8"
    )
    (donnees_19 / "journal.log").write_text(MAJOR_NGINX, encoding="utf-8")


def _ajouter(donnees_19, *cles):
    chemin = donnees_19 / "alertes_envoyees.json"
    liste = json.loads(chemin.read_text(encoding="utf-8"))
    liste.extend(cles)
    chemin.write_text(json.dumps(liste), encoding="utf-8")


def _amorcer_puis_deux_alertes(tmp_path, donnees_19):
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    journal = (donnees_19 / "journal.log").read_text(encoding="utf-8")
    for cve, titre in (
        ("CVE-2026-200001", "Missing Authentication Vulnerability in Example One."),
        ("CVE-2026-200002", "Buffer Overflow Vulnerability in Example Two."),
    ):
        journal += f"2026-12-19 18:18:00 INFO    major 15 [GitHub Advisory] {cve}: {titre}\n"
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, "cve:CVE-2026-200001", "cve:CVE-2026-200002")


def _args(tmp_path, donnees_19, *suite):
    if suite and suite[0] == "alertes" and "--sans-page" not in suite:
        suite = (*suite, "--sans-page")
    return [
        "--donnees", str(donnees_19),
        "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"),
        *suite,
    ]


def _etat(tmp_path):
    return json.loads((tmp_path / "state" / "publications.json").read_text(encoding="utf-8"))


def test_amorcage_memorise_sans_poster(tmp_path, donnees_19, capsys, monkeypatch):
    _preparer(donnees_19)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)

    def interdit(**kwargs):  # pragma: no cover - ne doit pas être appelé
        raise AssertionError("aucun réseau à l'amorçage")

    monkeypatch.setattr(cli.bluesky, "publier", interdit)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    etat = _etat(tmp_path)
    assert etat["alertes_vues"] == CLES_INITIALES
    assert "Amorçage" in capsys.readouterr().out


def test_dry_run_montre_les_alertes_sans_rien_ecrire(tmp_path, donnees_19, capsys, monkeypatch):
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0  # amorçage
    _ajouter(donnees_19, "https://nvd.nist.gov/vuln/detail/CVE-2026-107811", "cve:CVE-2026-107811")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")

    def interdit(**kwargs):  # pragma: no cover
        raise AssertionError("réseau interdit en dry-run")

    monkeypatch.setattr(cli.bluesky, "publier", interdit)
    avant = (tmp_path / "state" / "publications.json").read_text(encoding="utf-8")
    assert cli.main(_args(tmp_path, donnees_19, "alertes", "--dry-run")) == 0
    sortie = capsys.readouterr().out
    assert "🚨 New #Cybersecurity alerts" in sortie and "KEV CVE-2026-107811: nginxui, nginx_ui" in sortie
    assert "[dry-run]" in sortie
    assert (tmp_path / "state" / "publications.json").read_text(encoding="utf-8") == avant


def test_nouvelle_alerte_publiee_puis_jamais_repetee(tmp_path, donnees_19, capsys, monkeypatch):
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    _ajouter(donnees_19, "https://nvd.nist.gov/vuln/detail/CVE-2026-107811", "cve:CVE-2026-107811")
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "")  # X muet : seul Bluesky publie
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    appels = []

    def faux(**kwargs):
        appels.append(kwargs)
        return bluesky.Publication(
            uri="at://did:plc:test/app.bsky.feed.post/secdaily-alerte", cid="cid", deja_presente=False
        )

    monkeypatch.setattr(cli.bluesky, "publier", faux)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(appels) == 1
    etat = _etat(tmp_path)
    cle_alerte = "alerte-2026-12-19-CVE-2026-107811"
    assert appels[0]["jour"] == cle_alerte
    assert appels[0]["texte"].startswith("🚨 New #Cybersecurity alerts\n- KEV CVE-2026-107811: ")
    entree = etat["journees"][cle_alerte]["bluesky"]
    assert entree["statut"] == "publie"
    assert "cve:CVE-2026-107811" in etat["alertes_vues"]
    assert "cve:CVE-2024-0000" in etat["alertes_vues"]

    capsys.readouterr()
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(appels) == 1
    assert "Aucune nouvelle alerte" in capsys.readouterr().out


def test_sans_reseau_configure_les_cles_sont_memorisees_sans_poster(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    _ajouter(donnees_19, "cve:CVE-2026-107811")
    for nom in ("SECD_SOCIAL_BLUESKY_IDENTIFIER", "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
                "SECD_SOCIAL_X_TOKEN"):
        monkeypatch.delenv(nom, raising=False)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert "Aucun réseau configuré" in capsys.readouterr().out
    assert "cve:CVE-2026-107811" in _etat(tmp_path)["alertes_vues"]


def test_issue_incertaine_laisse_les_cles_a_reprendre(tmp_path, donnees_19, capsys, monkeypatch):
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    _ajouter(donnees_19, "cve:CVE-2026-107811")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    appels = []

    def faux(**kwargs):
        appels.append(kwargs)
        raise IssueIncertaine("Bluesky putRecord : timeout")

    monkeypatch.setattr(cli.bluesky, "publier", faux)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    etat = _etat(tmp_path)
    assert "cve:CVE-2026-107811" not in etat["alertes_vues"]
    assert etat["journees"]["alerte-2026-12-19-CVE-2026-107811"]["bluesky"]["statut"] == "incertain"

    # Bluesky reprend sous la même clé de jour ; l'état « incertain » ne bloque pas.
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert len(appels) == 2


def test_quotidien_dry_run_construit_sans_reseau_ni_etat(tmp_path, donnees_19, capsys, monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)

    def interdit(**kwargs):  # pragma: no cover
        raise AssertionError("réseau interdit en dry-run")

    monkeypatch.setattr(cli.bluesky, "publier", interdit)
    assert cli.main(_args(tmp_path, donnees_19, "quotidien", "--dry-run", "--sans-page")) == 0
    sortie = capsys.readouterr().out
    assert (tmp_path / "site" / "social" / "2026-12-19.html").is_file()
    assert "[dry-run] publierait bluesky" in sortie
    assert not (tmp_path / "state").exists()


def test_quotidien_sans_reseau_configure_ecrit_seulement_la_page(
    tmp_path, donnees_19, capsys, monkeypatch
):
    for nom in ("SECD_SOCIAL_BLUESKY_IDENTIFIER", "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
                "SECD_SOCIAL_X_TOKEN"):
        monkeypatch.delenv(nom, raising=False)
    assert cli.main(_args(tmp_path, donnees_19, "quotidien", "--sans-page")) == 0
    sortie = capsys.readouterr().out
    assert "Aucun réseau configuré" in sortie
    assert (tmp_path / "site" / "social" / "2026-12-19.html").is_file()
    assert not (tmp_path / "state" / "publications.json").exists()


def test_quotidien_sans_rapport_du_jour_nechoue_pas(tmp_path, donnees_19, capsys, monkeypatch):
    for nom in ("SECD_SOCIAL_BLUESKY_IDENTIFIER", "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
                "SECD_SOCIAL_X_TOKEN"):
        monkeypatch.delenv(nom, raising=False)
    args = _args(tmp_path, donnees_19, "quotidien", "--sans-page")
    args[args.index("2026-12-19")] = "2026-12-25"
    assert cli.main(args) == 0
    assert "indisponible" in capsys.readouterr().out


def test_un_echec_partiel_puis_une_nouvelle_alerte_ne_republie_pas_les_precedentes(
    tmp_path, donnees_19, monkeypatch
):
    """X a livré A,B ; Bluesky échoue ; C arrive. X reprend C seul, Bluesky rejoue A,B puis C."""
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    journal = (donnees_19 / "journal.log").read_text(encoding="utf-8")
    for cve, titre in (
        ("CVE-2026-200001", "Missing Authentication Vulnerability in Example One."),
        ("CVE-2026-200002", "Buffer Overflow Vulnerability in Example Two."),
    ):
        journal += f"2026-12-19 18:18:00 INFO    major 15 [GitHub Advisory] {cve}: {titre}\n"
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, "cve:CVE-2026-200001", "cve:CVE-2026-200002")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton")
    posts_b, posts_x = [], []
    etat_bluesky = {"panne": True}

    def publier_b(**kwargs):
        if etat_bluesky["panne"]:
            raise IssueIncertaine("Bluesky putRecord : timeout")
        posts_b.append(kwargs["texte"])
        return bluesky.Publication(uri="at://x/y/z", cid="cid", deja_presente=False)

    def publier_x(*, jeton, texte):
        del jeton
        posts_x.append(texte)
        return x_api.PublicationX(id=str(len(posts_x)))

    monkeypatch.setattr(cli.bluesky, "publier", publier_b)
    monkeypatch.setattr(cli.x_api, "publier", publier_x)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert len(posts_x) == 1
    assert "CVE-2026-200001" in posts_x[0] and "CVE-2026-200002" in posts_x[0]
    etat_bluesky["panne"] = False
    journal += ("2026-12-19 19:18:00 INFO    major 15 [GitHub Advisory] "
                "CVE-2026-200003: Missing Authorization Vulnerability in Example Three.\n")
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, "cve:CVE-2026-200003")

    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts_x) == 2
    assert "CVE-2026-200003" in posts_x[1]
    assert "CVE-2026-200001" not in posts_x[1] and "CVE-2026-200002" not in posts_x[1]
    assert len(posts_b) == 2
    assert "CVE-2026-200001" in posts_b[0]
    assert "CVE-2026-200002" in posts_b[0]
    assert "CVE-2026-200003" not in posts_b[0]
    assert "CVE-2026-200003" in posts_b[1]
    assert "CVE-2026-200001" not in posts_b[1] and "CVE-2026-200002" not in posts_b[1]


def test_un_lot_plus_long_que_le_message_reste_un_seul_post(
    tmp_path, donnees_19, monkeypatch
):
    """Les alertes en surnombre sont sur la page (« +N more »), pas dans un second post."""
    _preparer(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    journal = (donnees_19 / "journal.log").read_text(encoding="utf-8")
    cles = []
    for numero in range(1, 5):
        cve = f"CVE-2026-30000{numero}"
        cles.append("cve:" + cve)
        journal += (
            f"2026-12-19 18:18:00 INFO    major 15 [GitHub Advisory] {cve}: "
            "Missing Authentication for Critical Functionality Vulnerability in Example Product.\n"
        )
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, *cles)
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)
    posts = []

    def faux(**kwargs):
        posts.append(kwargs["texte"])
        return bluesky.Publication(uri="at://x/y/z", cid="cid", deja_presente=False)

    monkeypatch.setattr(cli.bluesky, "publier", faux)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts) == 1
    assert "more on the page" in posts[0]
    assert all("cve:" + f"CVE-2026-30000{n}" in _etat(tmp_path)["alertes_vues"]
               for n in range(1, 5))


def test_succes_du_lot_x_ecrit_les_deux_cles_ensemble(
    tmp_path, donnees_19, monkeypatch
):
    _amorcer_puis_deux_alertes(tmp_path, donnees_19)
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-factice")
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", raising=False)
    posts = []

    def faux_x(*, jeton, texte):
        del jeton
        posts.append(texte)
        return x_api.PublicationX(id=str(len(posts)))

    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    original = cli.etat_mod.enregistrer
    ecritures = []

    def capturer(chemin, etat):
        ecritures.append(json.loads(json.dumps(etat)))
        original(chemin, etat)

    monkeypatch.setattr(cli.etat_mod, "enregistrer", capturer)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts) == 1
    premiere_ecriture_publiee = next(
        etat
        for etat in ecritures
        if any(
            etat.get("journees", {}).get(cle, {}).get("x", {}).get("statut") == "publie"
            for cle in (CLE_A, CLE_B)
        )
    )
    assert premiere_ecriture_publiee["journees"][CLE_A]["x"]["statut"] == "publie"
    assert premiere_ecriture_publiee["journees"][CLE_B]["x"]["statut"] == "publie"


def test_coupure_avant_ecriture_du_lot_x_ne_renvoie_pas(
    tmp_path, donnees_19, monkeypatch
):
    _amorcer_puis_deux_alertes(tmp_path, donnees_19)
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-factice")
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", raising=False)
    posts = []

    def faux_x(*, jeton, texte):
        del jeton
        posts.append(texte)
        return x_api.PublicationX(id=str(len(posts)))

    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    original = cli.etat_mod.enregistrer
    coupure = {"active": True}

    def enregistrer_avec_coupure(chemin, etat):
        statuts = [
            etat.get("journees", {}).get(cle, {}).get("x", {}).get("statut")
            for cle in (CLE_A, CLE_B)
        ]
        if coupure["active"] and statuts == ["publie", "publie"]:
            raise OSError("coupure simulée avant l'écriture du lot")
        original(chemin, etat)

    monkeypatch.setattr(cli.etat_mod, "enregistrer", enregistrer_avec_coupure)
    with pytest.raises(OSError):
        cli.main(_args(tmp_path, donnees_19, "alertes"))
    assert len(posts) == 1
    assert "CVE-2026-200001" in posts[0] and "CVE-2026-200002" in posts[0]
    etat = _etat(tmp_path)
    assert etat["journees"][CLE_A]["x"]["statut"] == "en_cours"
    assert etat["journees"].get(CLE_B, {}).get("x", {}).get("statut") != "publie"

    coupure["active"] = False
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert len(posts) == 1


def test_coupure_avant_ecriture_du_lot_bluesky_reprend_sous_la_meme_cle(
    tmp_path, donnees_19, monkeypatch
):
    _amorcer_puis_deux_alertes(tmp_path, donnees_19)
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)
    appels = []
    posts = {}

    def faux_b(**kwargs):
        jour = kwargs["jour"]
        texte = kwargs["texte"]
        appels.append(jour)
        if jour in posts:
            assert posts[jour] == texte
            return bluesky.Publication(
                uri=f"at://did:plc:test/app.bsky.feed.post/{jour}",
                cid="cid",
                deja_presente=True,
            )
        posts[jour] = texte
        return bluesky.Publication(
            uri=f"at://did:plc:test/app.bsky.feed.post/{jour}",
            cid="cid",
            deja_presente=False,
        )

    monkeypatch.setattr(cli.bluesky, "publier", faux_b)
    original = cli.etat_mod.enregistrer
    coupure = {"active": True}

    def enregistrer_avec_coupure(chemin, etat):
        statuts = [
            etat.get("journees", {}).get(cle, {}).get("bluesky", {}).get("statut")
            for cle in (CLE_A, CLE_B)
        ]
        if coupure["active"] and statuts == ["publie", "publie"]:
            raise OSError("coupure simulée avant l'écriture du lot")
        original(chemin, etat)

    monkeypatch.setattr(cli.etat_mod, "enregistrer", enregistrer_avec_coupure)
    with pytest.raises(OSError):
        cli.main(_args(tmp_path, donnees_19, "alertes"))
    assert appels == [CLE_A]
    assert set(posts) == {CLE_A}
    etat = _etat(tmp_path)
    assert etat["journees"][CLE_A]["bluesky"]["statut"] == "en_cours"
    assert etat["journees"].get(CLE_B, {}).get("bluesky", {}).get("statut") != "publie"

    coupure["active"] = False
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert appels == [CLE_A, CLE_A]
    assert set(posts) == {CLE_A}
    etat_final = _etat(tmp_path)
    assert etat_final["journees"][CLE_A]["bluesky"]["statut"] == "publie"
    assert etat_final["journees"][CLE_B]["bluesky"]["statut"] == "publie"
    assert "cve:CVE-2026-200001" in etat_final["alertes_vues"]
    assert "cve:CVE-2026-200002" in etat_final["alertes_vues"]


def test_coupure_puis_nouvelle_alerte_rejoue_le_lot_origine_puis_publie_la_nouvelle(
    tmp_path, donnees_19, monkeypatch
):
    _amorcer_puis_deux_alertes(tmp_path, donnees_19)
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)
    appels = []
    posts = {}

    def faux_b(**kwargs):
        jour = kwargs["jour"]
        texte = kwargs["texte"]
        appels.append(jour)
        if jour in posts:
            if posts[jour] != texte:
                raise RefusDefinitif("contenu distant différent")
            return bluesky.Publication(
                uri=f"at://did:plc:test/app.bsky.feed.post/{jour}",
                cid="cid",
                deja_presente=True,
            )
        posts[jour] = texte
        return bluesky.Publication(
            uri=f"at://did:plc:test/app.bsky.feed.post/{jour}",
            cid="cid",
            deja_presente=False,
        )

    monkeypatch.setattr(cli.bluesky, "publier", faux_b)
    original = cli.etat_mod.enregistrer
    coupure = {"active": True}

    def enregistrer_avec_coupure(chemin, etat):
        statuts = [
            etat.get("journees", {}).get(cle, {}).get("bluesky", {}).get("statut")
            for cle in (CLE_A, CLE_B)
        ]
        if coupure["active"] and statuts == ["publie", "publie"]:
            raise OSError("coupure simulée avant l'écriture du lot")
        original(chemin, etat)

    monkeypatch.setattr(cli.etat_mod, "enregistrer", enregistrer_avec_coupure)
    with pytest.raises(OSError):
        cli.main(_args(tmp_path, donnees_19, "alertes"))
    etat_coupure = _etat(tmp_path)
    entree = etat_coupure["journees"][CLE_A]["bluesky"]
    assert entree["cles_lot"] == [CLE_A, CLE_B]
    assert "CVE-2026-200001" in entree["texte_lot"]
    assert "CVE-2026-200002" in entree["texte_lot"]
    assert posts == {CLE_A: entree["texte_lot"]}

    journal = (donnees_19 / "journal.log").read_text(encoding="utf-8")
    journal += ("2026-12-19 19:18:00 INFO    major 15 [GitHub Advisory] "
                "CVE-2026-200003: Missing Authorization Vulnerability in Example Three.\n")
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, "cve:CVE-2026-200003")
    coupure["active"] = False

    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert appels == [CLE_A, CLE_A, CLE_C]
    assert set(posts) == {CLE_A, CLE_C}
    assert "CVE-2026-200001" in posts[CLE_A]
    assert "CVE-2026-200002" in posts[CLE_A]
    assert "CVE-2026-200003" not in posts[CLE_A]
    assert "CVE-2026-200003" in posts[CLE_C]
    assert "CVE-2026-200001" not in posts[CLE_C]
    etat_final = _etat(tmp_path)
    for cle in (CLE_A, CLE_B, CLE_C):
        assert etat_final["journees"][cle]["bluesky"]["statut"] == "publie"
    assert "cles_lot" not in etat_final["journees"][CLE_A]["bluesky"]
    assert "texte_lot" not in etat_final["journees"][CLE_A]["bluesky"]
    assert "cve:CVE-2026-200003" in etat_final["alertes_vues"]


def test_lot_x_suspendu_reste_bloque_si_une_nouvelle_alerte_arrive(
    tmp_path, donnees_19, monkeypatch
):
    _amorcer_puis_deux_alertes(tmp_path, donnees_19)
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-factice")
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", raising=False)
    posts = []

    def faux_x(*, jeton, texte):
        del jeton
        posts.append(texte)
        return x_api.PublicationX(id=str(len(posts)))

    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    original = cli.etat_mod.enregistrer
    coupure = {"active": True}

    def enregistrer_avec_coupure(chemin, etat):
        statuts = [
            etat.get("journees", {}).get(cle, {}).get("x", {}).get("statut")
            for cle in (CLE_A, CLE_B)
        ]
        if coupure["active"] and statuts == ["publie", "publie"]:
            raise OSError("coupure simulée avant l'écriture du lot")
        original(chemin, etat)

    monkeypatch.setattr(cli.etat_mod, "enregistrer", enregistrer_avec_coupure)
    with pytest.raises(OSError):
        cli.main(_args(tmp_path, donnees_19, "alertes"))
    assert len(posts) == 1

    journal = (donnees_19 / "journal.log").read_text(encoding="utf-8")
    journal += ("2026-12-19 19:18:00 INFO    major 15 [GitHub Advisory] "
                "CVE-2026-200003: Missing Authorization Vulnerability in Example Three.\n")
    (donnees_19 / "journal.log").write_text(journal, encoding="utf-8")
    _ajouter(donnees_19, "cve:CVE-2026-200003")
    coupure["active"] = False

    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert len(posts) == 1
    etat = _etat(tmp_path)
    assert etat["journees"][CLE_A]["x"]["statut"] == "en_cours"
    assert etat["journees"][CLE_A]["x"]["cles_lot"] == [CLE_A, CLE_B]
    assert etat["journees"].get(CLE_B, {}).get("x", {}).get("statut") != "publie"
    assert CLE_C not in etat["journees"]
    assert "cve:CVE-2026-200003" not in etat["alertes_vues"]
