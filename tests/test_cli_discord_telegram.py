"""CLI : Discord et Telegram comme canaux de publication, sans secret persisté."""

from __future__ import annotations

import json

import pytest

from secdailybrief_social import cli, discord_api, lecture, redaction, telegram
from secdailybrief_social.erreurs import IssueIncertaine

WEBHOOK = (
    "https://discord.com/api/webhooks/"
    + "123456789012345678"
    + "/"
    + "abcdefghijklmnopqrstuvwxyz"
    + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    + "0123456789_-"
)
JETON = "123456789:" + "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
CHAT = "-1001234567890"
MAJOR_NGINX = (
    "2026-12-19 17:18:00 INFO    major 14 [VulnCheck KEV] "
    "CVE-2026-107811: nginxui nginx_ui\n"
)
CLES_INITIALES = ["https://old.example/article", "cve:CVE-2024-0000"]
CLE_ALERTE = "alerte-2026-12-19-CVE-2026-107811"
RESEAUX_ENV = (
    "SECD_SOCIAL_BLUESKY_IDENTIFIER",
    "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
    "SECD_SOCIAL_X_TOKEN",
    "SECD_SOCIAL_DISCORD_WEBHOOK",
    "SECD_SOCIAL_TELEGRAM_TOKEN",
    "SECD_SOCIAL_TELEGRAM_CHAT",
)


def _sans_reseaux(monkeypatch) -> None:
    for nom in RESEAUX_ENV:
        monkeypatch.delenv(nom, raising=False)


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
    return json.loads(
        (tmp_path / "state" / "publications.json").read_text(encoding="utf-8")
    )


def _texte_etat(tmp_path) -> str:
    return (tmp_path / "state" / "publications.json").read_text(encoding="utf-8")


def _activer_discord(monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_DISCORD_WEBHOOK", WEBHOOK)


def _activer_telegram(monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_TELEGRAM_TOKEN", JETON)
    monkeypatch.setenv("SECD_SOCIAL_TELEGRAM_CHAT", CHAT)


def test_apercu_expose_les_quatre_reseaux(tmp_path, donnees_19, capsys, monkeypatch):
    _sans_reseaux(monkeypatch)
    assert cli.main(_args(tmp_path, donnees_19, "apercu")) == 0
    sortie = capsys.readouterr().out
    for reseau in ("x", "bluesky", "discord", "telegram"):
        assert f"--- {reseau} :" in sortie
    assert "discord" in cli._compositions(lecture.charger_journee(donnees_19, "2026-12-19"))


def test_compositions_discord_et_telegram_respectent_leurs_limites(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert set(compositions) == {"x", "bluesky", "discord", "telegram"}
    assert compositions["discord"].limite == redaction.LIMITE_DISCORD
    assert compositions["telegram"].limite == redaction.LIMITE_TELEGRAM
    assert compositions["discord"].poids == redaction.longueur_utf16(
        compositions["discord"].texte
    )
    assert compositions["telegram"].poids == redaction.longueur_utf16(
        compositions["telegram"].texte
    )
    assert compositions["discord"].poids <= redaction.LIMITE_DISCORD
    assert compositions["telegram"].poids <= redaction.LIMITE_TELEGRAM
    assert "Barracuda ESG" in compositions["discord"].texte
    assert "Barracuda ESG" in compositions["telegram"].texte


def test_build_ecrit_aussi_les_textes_discord_et_telegram(tmp_path, donnees_19):
    assert cli.main(_args(tmp_path, donnees_19, "build")) == 0
    dossier = tmp_path / "site" / "social"
    for reseau in ("discord", "telegram"):
        assert (dossier / f"2026-12-19.{reseau}.txt").is_file()
    resume = json.loads((dossier / "2026-12-19.json").read_text(encoding="utf-8"))
    assert set(resume["textes"]) == {"x", "bluesky", "discord", "telegram"}


def test_discord_et_telegram_sont_configures_par_leurs_variables(
    monkeypatch,
):
    _sans_reseaux(monkeypatch)
    assert cli._reseaux_configures() == []
    _activer_discord(monkeypatch)
    _activer_telegram(monkeypatch)
    assert cli._reseaux_configures() == ["discord", "telegram"]


def test_publier_discord_heureux_puis_deja_publie(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    _activer_discord(monkeypatch)
    appels = []

    def faux_publier(*, webhook, texte):
        appels.append((webhook, texte))
        return discord_api.PublicationDiscord(id="77")

    monkeypatch.setattr(cli.discord_api, "publier", faux_publier)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "discord")) == 0
    assert len(appels) == 1
    assert appels[0][0] == WEBHOOK
    assert appels[0][1].startswith("Today: 92 critical alerts / 412. Infra risk:")
    assert redaction.longueur_utf16(appels[0][1]) <= redaction.LIMITE_DISCORD
    entree = _etat(tmp_path)["journees"]["2026-12-19"]["discord"]
    assert entree["statut"] == "publie" and entree["id"] == "77"
    assert WEBHOOK not in _texte_etat(tmp_path)
    capsys.readouterr()
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "discord")) == 0
    assert len(appels) == 1
    assert "déjà publié" in capsys.readouterr().out


def test_publier_telegram_heureux_puis_deja_publie(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    _activer_telegram(monkeypatch)
    appels = []

    def faux_publier(*, jeton, chat, texte):
        appels.append((jeton, chat, texte))
        return telegram.PublicationTelegram(message_id=88)

    monkeypatch.setattr(cli.telegram, "publier", faux_publier)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "telegram")) == 0
    assert len(appels) == 1
    assert appels[0][:2] == (JETON, CHAT)
    assert appels[0][2].startswith("Today: 92 critical alerts / 412. Infra risk:")
    assert redaction.longueur_utf16(appels[0][2]) <= redaction.LIMITE_TELEGRAM
    entree = _etat(tmp_path)["journees"]["2026-12-19"]["telegram"]
    assert entree["statut"] == "publie" and entree["id"] == "88"
    etat = _texte_etat(tmp_path)
    assert JETON not in etat and CHAT not in etat
    capsys.readouterr()
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "telegram")) == 0
    assert len(appels) == 1
    assert "déjà publié" in capsys.readouterr().out


def test_publier_sans_configuration_refuse_avant_ecriture(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "discord")) == 2
    assert "SECD_SOCIAL_DISCORD_WEBHOOK" in capsys.readouterr().err
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "telegram")) == 2
    assert "SECD_SOCIAL_TELEGRAM_TOKEN" in capsys.readouterr().err
    assert not (tmp_path / "state" / "publications.json").exists()


@pytest.mark.parametrize(
    ("present", "absent", "valeur"),
    [
        ("SECD_SOCIAL_TELEGRAM_TOKEN", "SECD_SOCIAL_TELEGRAM_CHAT", JETON),
        ("SECD_SOCIAL_TELEGRAM_CHAT", "SECD_SOCIAL_TELEGRAM_TOKEN", CHAT),
    ],
)
def test_publier_telegram_nomme_la_seule_variable_manquante(
    tmp_path, donnees_19, capsys, monkeypatch, present, absent, valeur
):
    _sans_reseaux(monkeypatch)
    monkeypatch.setenv(present, valeur)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "telegram")) == 2
    erreur = capsys.readouterr().err
    assert absent in erreur
    assert present not in erreur
    assert not (tmp_path / "state" / "publications.json").exists()


@pytest.mark.parametrize("reseau", ["discord", "telegram"])
def test_issue_incertaine_discord_ou_telegram_interdit_le_renvoi_automatique(
    tmp_path, donnees_19, capsys, monkeypatch, reseau
):
    _sans_reseaux(monkeypatch)

    def echoue(**kwargs):
        del kwargs
        raise IssueIncertaine(f"{reseau.capitalize()} : timeout")

    if reseau == "discord":
        _activer_discord(monkeypatch)
        monkeypatch.setattr(cli.discord_api, "publier", echoue)
    else:
        _activer_telegram(monkeypatch)
        monkeypatch.setattr(cli.telegram, "publier", echoue)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", reseau)) == 1
    assert _etat(tmp_path)["journees"]["2026-12-19"][reseau]["statut"] == "incertain"
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", reseau)) == 2
    assert "refusée" in capsys.readouterr().err


def _preparer_alertes(donnees_19):
    (donnees_19 / "alertes_envoyees.json").write_text(
        json.dumps(CLES_INITIALES), encoding="utf-8"
    )
    (donnees_19 / "journal.log").write_text(MAJOR_NGINX, encoding="utf-8")


def _ajouter_alerte(donnees_19):
    chemin = donnees_19 / "alertes_envoyees.json"
    liste = json.loads(chemin.read_text(encoding="utf-8"))
    liste.append("cve:CVE-2026-107811")
    chemin.write_text(json.dumps(liste), encoding="utf-8")


def test_alertes_publiees_sur_discord_et_telegram_puis_non_repetees(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    _preparer_alertes(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0  # amorçage
    _ajouter_alerte(donnees_19)
    _activer_discord(monkeypatch)
    _activer_telegram(monkeypatch)
    posts_discord, posts_telegram = [], []

    def publier_discord(*, webhook, texte):
        assert webhook == WEBHOOK
        posts_discord.append(texte)
        return discord_api.PublicationDiscord(id="101")

    def publier_telegram(*, jeton, chat, texte):
        assert (jeton, chat) == (JETON, CHAT)
        posts_telegram.append(texte)
        return telegram.PublicationTelegram(message_id=102)

    monkeypatch.setattr(cli.discord_api, "publier", publier_discord)
    monkeypatch.setattr(cli.telegram, "publier", publier_telegram)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts_discord) == 1 and len(posts_telegram) == 1
    for texte in (posts_discord[0], posts_telegram[0]):
        assert texte.startswith("🚨 New #Cybersecurity alerts")
        assert "KEV CVE-2026-107811" in texte
        assert "Details: " in texte
    assert redaction.longueur_utf16(posts_discord[0]) <= redaction.LIMITE_DISCORD
    assert redaction.longueur_utf16(posts_telegram[0]) <= redaction.LIMITE_TELEGRAM
    etat = _etat(tmp_path)
    assert etat["journees"][CLE_ALERTE]["discord"]["statut"] == "publie"
    assert etat["journees"][CLE_ALERTE]["telegram"]["statut"] == "publie"
    assert "cve:CVE-2026-107811" in etat["alertes_vues"]
    contenu_etat = _texte_etat(tmp_path)
    assert WEBHOOK not in contenu_etat and JETON not in contenu_etat
    capsys.readouterr()
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts_discord) == 1 and len(posts_telegram) == 1
    assert "Aucune nouvelle alerte" in capsys.readouterr().out


@pytest.mark.parametrize("reseau", ["discord", "telegram"])
def test_issue_incertaine_sur_une_alerte_discord_ou_telegram_ne_renvoie_pas(
    tmp_path, donnees_19, capsys, monkeypatch, reseau
):
    _sans_reseaux(monkeypatch)
    _preparer_alertes(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    _ajouter_alerte(donnees_19)

    def echoue(**kwargs):
        del kwargs
        raise IssueIncertaine(f"{reseau.capitalize()} : timeout")

    if reseau == "discord":
        _activer_discord(monkeypatch)
        monkeypatch.setattr(cli.discord_api, "publier", echoue)
    else:
        _activer_telegram(monkeypatch)
        monkeypatch.setattr(cli.telegram, "publier", echoue)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert "issue incertaine" in capsys.readouterr().err
    etat = _etat(tmp_path)
    assert etat["journees"][CLE_ALERTE][reseau]["statut"] == "incertain"
    assert "cve:CVE-2026-107811" not in etat["alertes_vues"]
    # Un second passage ne renvoie pas le lot suspendu à l'aveugle.
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 1
    assert _etat(tmp_path)["journees"][CLE_ALERTE][reseau]["statut"] == "incertain"
    assert "cve:CVE-2026-107811" not in _etat(tmp_path)["alertes_vues"]
    assert "publication refusée" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("present", "absent", "valeur_presente", "valeur_absente"),
    [
        (
            "SECD_SOCIAL_TELEGRAM_TOKEN",
            "SECD_SOCIAL_TELEGRAM_CHAT",
            JETON,
            CHAT,
        ),
        (
            "SECD_SOCIAL_TELEGRAM_CHAT",
            "SECD_SOCIAL_TELEGRAM_TOKEN",
            CHAT,
            JETON,
        ),
    ],
)
def test_alerte_telegram_partielle_refusee_puis_publiee_apres_correction(
    tmp_path, donnees_19, capsys, monkeypatch, present, absent, valeur_presente,
    valeur_absente,
):
    _sans_reseaux(monkeypatch)
    _preparer_alertes(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0  # amorçage
    _ajouter_alerte(donnees_19)
    monkeypatch.setenv(present, valeur_presente)
    avant = _texte_etat(tmp_path)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 2
    assert absent in capsys.readouterr().err
    assert _texte_etat(tmp_path) == avant
    assert "cve:CVE-2026-107811" not in _etat(tmp_path)["alertes_vues"]

    monkeypatch.setenv(absent, valeur_absente)
    posts = []

    def faux_publier(*, jeton, chat, texte):
        posts.append((jeton, chat, texte))
        return telegram.PublicationTelegram(message_id=301)

    monkeypatch.setattr(cli.telegram, "publier", faux_publier)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    assert len(posts) == 1
    assert posts[0][:2] == (JETON, CHAT)
    assert "cve:CVE-2026-107811" in _etat(tmp_path)["alertes_vues"]


def test_quotidien_refuse_une_configuration_telegram_partielle_avant_ecriture(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    monkeypatch.setenv("SECD_SOCIAL_TELEGRAM_TOKEN", JETON)
    assert cli.main(_args(tmp_path, donnees_19, "quotidien", "--sans-page")) == 2
    assert "SECD_SOCIAL_TELEGRAM_CHAT" in capsys.readouterr().err
    assert not (tmp_path / "state" / "publications.json").exists()
    assert not (tmp_path / "site").exists()


def test_alertes_dry_run_affiche_les_canaux_sans_ecrire(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    _preparer_alertes(donnees_19)
    assert cli.main(_args(tmp_path, donnees_19, "alertes")) == 0
    _ajouter_alerte(donnees_19)
    _activer_discord(monkeypatch)
    _activer_telegram(monkeypatch)
    avant = _texte_etat(tmp_path)
    assert cli.main(_args(tmp_path, donnees_19, "alertes", "--dry-run")) == 0
    sortie = capsys.readouterr().out
    assert "[dry-run] lot de 1 alerte(s) → discord" in sortie
    assert "[dry-run] lot de 1 alerte(s) → telegram" in sortie
    assert _texte_etat(tmp_path) == avant


def test_quotidien_publie_aussi_sur_discord_et_telegram(
    tmp_path, donnees_19, capsys, monkeypatch
):
    _sans_reseaux(monkeypatch)
    _activer_discord(monkeypatch)
    _activer_telegram(monkeypatch)
    appels = []

    monkeypatch.setattr(
        cli.discord_api,
        "publier",
        lambda *, webhook, texte: (
            appels.append(("discord", webhook, texte)),
            discord_api.PublicationDiscord(id="201"),
        )[1],
    )
    monkeypatch.setattr(
        cli.telegram,
        "publier",
        lambda *, jeton, chat, texte: (
            appels.append(("telegram", (jeton, chat), texte)),
            telegram.PublicationTelegram(message_id=202),
        )[1],
    )
    assert cli.main(_args(tmp_path, donnees_19, "quotidien", "--sans-page")) == 0
    assert [appel[0] for appel in appels] == ["discord", "telegram"]
    dossier = tmp_path / "site" / "social"
    assert (dossier / "2026-12-19.discord.txt").is_file()
    assert (dossier / "2026-12-19.telegram.txt").is_file()
    etat = _etat(tmp_path)["journees"]["2026-12-19"]
    assert etat["discord"]["statut"] == "publie"
    assert etat["telegram"]["statut"] == "publie"
