"""CLI : aperçu, build, dry-run sans écriture, publication idempotente, reprises."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from secdailybrief_social import bluesky, cli, redaction, x_api
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif


def _aucun_appel_reseau(**kwargs):
    raise AssertionError("aucun transport ne doit être tenté")


EXEMPLE_X = "\n".join(
    [
        "Today: 92 critical alerts / 412. Infra risk:",
        "- Barracuda ESG: actively exploited, logs erasable (CVSS 9.8)",
        "- Mitel MiCollab/MiVoice: actively exploited (CVSS 9.9)",
        "- Langflow: automatable RCE",
        "Details: https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html",
        "Code: github.com/itsanewborn-GIT/SecDailyBrief",
    ]
)


def _args(tmp_path, donnees_19, *suite):
    return [
        "--donnees",
        str(donnees_19),
        "--date",
        "2026-12-19",
        "--etat",
        str(tmp_path / "state" / "publications.json"),
        "--sortie",
        str(tmp_path / "site"),
        *suite,
    ]


def _etat_lu(tmp_path):
    return json.loads((tmp_path / "state" / "publications.json").read_text(encoding="utf-8"))


def test_apercu_affiche_les_deux_textes_et_leurs_mesures(tmp_path, donnees_19, capsys):
    code = cli.main(_args(tmp_path, donnees_19, "apercu"))
    sortie = capsys.readouterr().out
    assert code == 0
    assert "253/280 pondérés" in sortie
    assert "295/300 caractères" in sortie
    assert EXEMPLE_X in sortie
    assert not (tmp_path / "state").exists()
    assert not (tmp_path / "site").exists()


def test_build_ecrit_page_textes_resume_et_index(tmp_path, donnees_19, capsys):
    code = cli.main(_args(tmp_path, donnees_19, "build"))
    assert code == 0
    dossier = tmp_path / "site" / "social"
    for nom in (
        "2026-12-19.html",
        "2026-12-19.x.txt",
        "2026-12-19.bluesky.txt",
        "2026-12-19.json",
        "index.html",
    ):
        assert (dossier / nom).is_file(), nom
    assert (dossier / "2026-12-19.x.txt").read_text(encoding="utf-8").rstrip("\n") == EXEMPLE_X
    page = (dossier / "2026-12-19.html").read_text(encoding="utf-8")
    assert "Barracuda ESG" in page and "Method" in page
    assert "2026-12-19.html" in (dossier / "index.html").read_text(encoding="utf-8")
    resume = json.loads((dossier / "2026-12-19.json").read_text(encoding="utf-8"))
    assert resume["compteurs"]["critiques"] == 92
    assert [r["nom"] for r in resume["retenus"]] == [
        "Barracuda ESG",
        "Mitel MiCollab/MiVoice",
        "Langflow",
    ]
    assert resume["textes"]["x"]["poids"] == 253
    assert resume["textes"]["x"]["limite"] == 280
    assert "x" in capsys.readouterr().out


def test_dry_run_bluesky_nappelle_pas_le_reseau_et_necrit_pas_detat(
    tmp_path, donnees_19, capsys, monkeypatch
):
    def interdit(**kwargs):  # pragma: no cover - ne doit jamais être appelé
        raise AssertionError("le réseau ne doit pas être appelé en dry-run")

    monkeypatch.setattr(cli.bluesky, "publier", interdit)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)
    code = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky", "--dry-run"))
    sortie = capsys.readouterr().out
    assert code == 0
    assert "[dry-run] bluesky : 295/300 caractères" in sortie
    assert "[dry-run] décision : publier" in sortie
    assert not (tmp_path / "state").exists()


def test_publier_sans_identifiants_refuse_avant_toute_ecriture(
    tmp_path, donnees_19, capsys, monkeypatch
):
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", raising=False)
    monkeypatch.delenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", raising=False)
    code = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky"))
    assert code == 2
    assert "SECD_SOCIAL_BLUESKY_IDENTIFIER" in capsys.readouterr().err
    assert not (tmp_path / "state" / "publications.json").exists()


def test_publication_bluesky_reussie_puis_deja_publie(tmp_path, donnees_19, capsys, monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    appels = []

    def faux_publier(**kwargs):
        appels.append(kwargs)
        return bluesky.Publication(uri="at://did:plc:test/app.bsky.feed.post/secdaily-2026-12-19",
                                   cid="bafy-cid", deja_presente=False)

    monkeypatch.setattr(cli.bluesky, "publier", faux_publier)
    code = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky"))
    assert code == 0
    assert len(appels) == 1
    texte_bluesky = appels[0]["texte"]
    assert texte_bluesky.startswith("Today: 92 critical alerts / 412. Infra risk:")
    assert "CVSS" not in texte_bluesky
    assert len(texte_bluesky) <= 300
    assert appels[0]["jour"] == "2026-12-19"
    entree = _etat_lu(tmp_path)["journees"]["2026-12-19"]["bluesky"]
    assert entree["statut"] == "publie"
    assert entree["uri"].endswith("secdaily-2026-12-19")
    assert entree["cid"] == "bafy-cid"
    contenu_etat = (tmp_path / "state" / "publications.json").read_text(encoding="utf-8")
    assert "mot-de-passe-app" not in contenu_etat

    code2 = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky"))
    assert code2 == 0
    assert len(appels) == 1  # aucun second envoi
    assert "déjà publié" in capsys.readouterr().out


def test_x_incertain_interdit_le_renvoi_automatique(tmp_path, donnees_19, capsys, monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-secret")
    appels = []

    def faux_x(**kwargs):
        appels.append(kwargs)
        raise IssueIncertaine("X API : timeout")

    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    code = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "x"))
    assert code == 1
    entree = _etat_lu(tmp_path)["journees"]["2026-12-19"]["x"]
    assert entree["statut"] == "incertain"
    assert "jeton-secret" not in (tmp_path / "state" / "publications.json").read_text(
        encoding="utf-8"
    )
    code2 = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "x"))
    assert code2 == 2
    assert len(appels) == 1
    assert "refusée" in capsys.readouterr().err


def test_refus_local_de_longueur_ne_note_pas_en_cours_et_ne_tente_pas_le_reseau(
    tmp_path, capsys, monkeypatch
):
    from secdailybrief_social.modele import Composition

    etat = {}
    chemin_etat = tmp_path / "state" / "publications.json"
    appels = []
    monkeypatch.setattr(cli.etat_mod, "noter", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.x_api, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli.bluesky, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli, "_jeton_x", lambda: "")
    composition = Composition(
        texte="x" * 281,
        poids=281,
        limite=redaction.LIMITE_X,
        nb_elements=0,
        avec_cvss=False,
        variante="test",
    )

    resultat = cli._executer_publication(
        etat, chemin_etat, "2026-12-19", "x", composition
    )

    assert resultat == "refuse"
    assert etat == {}
    assert appels == []
    assert not chemin_etat.exists()
    assert "incertaine" not in capsys.readouterr().err


def test_refus_local_de_longueur_bluesky_ne_note_pas_en_cours_ni_incertain(
    tmp_path, capsys, monkeypatch
):
    from secdailybrief_social.modele import Composition

    etat = {}
    chemin_etat = tmp_path / "state" / "publications.json"
    appels = []
    monkeypatch.setattr(cli.etat_mod, "noter", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.bluesky, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli.x_api, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli, "_jeton_x", lambda: "")
    composition = Composition(
        texte="x" * 301,
        poids=301,
        limite=redaction.LIMITE_BLUESKY,
        nb_elements=0,
        avec_cvss=False,
        variante="test",
    )

    resultat = cli._executer_publication(
        etat, chemin_etat, "2026-12-19", "bluesky", composition
    )

    assert resultat == "refuse"
    assert etat == {}
    assert appels == []
    assert not chemin_etat.exists()
    assert "incertaine" not in capsys.readouterr().err


def test_etat_publie_precede_le_refus_local_de_longueur(tmp_path, monkeypatch):
    from secdailybrief_social.modele import Composition

    texte = "x" * 281
    etat = {
        "version": 1,
        "journees": {
            "2026-12-19": {
                "x": {"statut": "publie", "empreinte": cli.etat_mod.empreinte("autre")}
            }
        },
    }
    chemin_etat = tmp_path / "state" / "publications.json"
    appels = []
    monkeypatch.setattr(cli.etat_mod, "noter", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.etat_mod, "enregistrer", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.x_api, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli.bluesky, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli, "_jeton_x", lambda: "")
    composition = Composition(
        texte=texte,
        poids=281,
        limite=redaction.LIMITE_X,
        nb_elements=0,
        avec_cvss=False,
        variante="test",
    )

    resultat = cli._executer_publication(etat, chemin_etat, "2026-12-19", "x", composition)

    assert resultat == "deja_publie"
    assert appels == []
    assert not chemin_etat.exists()


def test_reseau_inconnu_leve_avant_toute_ecriture(tmp_path, monkeypatch):
    from secdailybrief_social.modele import Composition

    appels = []
    monkeypatch.setattr(cli.etat_mod, "noter", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.etat_mod, "enregistrer", lambda *args, **kwargs: appels.append(args))
    monkeypatch.setattr(cli.x_api, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli.bluesky, "publier", _aucun_appel_reseau)
    monkeypatch.setattr(cli, "_jeton_x", lambda: "")
    composition = Composition(
        texte="valid",
        poids=5,
        limite=300,
        nb_elements=0,
        avec_cvss=False,
        variante="test",
    )

    with pytest.raises(ValueError, match="réseau inconnu"):
        cli._executer_publication(
            {}, tmp_path / "state.json", "2026-12-19", "mastodon", composition
        )

    assert appels == []
    assert not (tmp_path / "state.json").exists()


def test_publication_bluesky_accepte_la_mesure_nfc_de_300(tmp_path, monkeypatch):
    from secdailybrief_social.modele import Composition

    texte = "x" * 299 + "e\u0301"
    assert len(texte) == 301
    assert redaction.longueur_bluesky(texte) == 300
    appels = []
    monkeypatch.setattr(cli, "_identifiants_bluesky", lambda: ("user", "app-password"))

    def publier(**kwargs):
        appels.append(kwargs)
        return bluesky.Publication(uri="at://did:plc:test/post", cid="cid-test", deja_presente=False)

    monkeypatch.setattr(cli.bluesky, "publier", publier)
    composition = Composition(
        texte=texte,
        poids=300,
        limite=300,
        nb_elements=0,
        avec_cvss=False,
        variante="test",
    )
    etat = {}

    resultat = cli._executer_publication(
        etat, tmp_path / "state.json", "2026-12-19", "bluesky", composition
    )

    assert resultat == "publie"
    assert len(appels) == 1
    assert appels[0]["texte"] == texte
    assert len(appels[0]["texte"]) == 301
    assert redaction.longueur_bluesky(appels[0]["texte"]) == 300


def test_x_refus_definitif_puis_reprise_reussie(tmp_path, donnees_19, capsys, monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-secret")
    appels = []

    def faux_x(**kwargs):
        appels.append(kwargs)
        if len(appels) == 1:
            raise RefusDefinitif("X API : HTTP 403 Forbidden")
        return x_api.PublicationX(id="42")

    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "x")) == 1
    assert _etat_lu(tmp_path)["journees"]["2026-12-19"]["x"]["statut"] == "echec"
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "x")) == 0
    entree = _etat_lu(tmp_path)["journees"]["2026-12-19"]["x"]
    assert entree["statut"] == "publie"
    assert entree["id"] == "42"
    assert len(appels) == 2


def test_les_deux_reseaux_sont_independants(tmp_path, donnees_19, capsys, monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "jeton-secret")

    def faux_b(**kwargs):
        return bluesky.Publication(uri="at://x/y/z", cid="cid", deja_presente=False)

    def faux_x(**kwargs):
        return x_api.PublicationX(id="42")

    monkeypatch.setattr(cli.bluesky, "publier", faux_b)
    monkeypatch.setattr(cli.x_api, "publier", faux_x)
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky")) == 0
    state = _etat_lu(tmp_path)
    assert set(state["journees"]["2026-12-19"]) == {"bluesky"}
    assert cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "x")) == 0
    state = _etat_lu(tmp_path)
    assert set(state["journees"]["2026-12-19"]) == {"bluesky", "x"}


def test_etat_illisible_refuse_la_publication(tmp_path, donnees_19, capsys):
    chemin = tmp_path / "state" / "publications.json"
    chemin.parent.mkdir(parents=True)
    chemin.write_text("{corrompu", encoding="utf-8")
    code = cli.main(_args(tmp_path, donnees_19, "publier", "--reseau", "bluesky", "--dry-run"))
    assert code == 2
    assert "Publication refusée" in capsys.readouterr().err


def test_date_inconnue_rend_2(tmp_path, donnees_19, capsys):
    args = _args(tmp_path, donnees_19, "apercu")
    args[args.index("2026-12-19")] = "2026-12-25"
    code = cli.main(args)
    assert code == 2
    assert "Erreur" in capsys.readouterr().err


def test_la_page_publique_est_celle_du_gabarit(tmp_path, donnees_19):
    assert redaction.url_page("2026-12-19") == (
        "https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html"
    )


def test_l_arobase_collee_au_handle_est_retiree(monkeypatch):
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "@moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "mot-de-passe-app")
    assert cli._identifiants_bluesky() == ("moi.bsky.social", "mot-de-passe-app")


def test_identifiants_absents_restent_refuses_sous_python_optimise(tmp_path):
    script = textwrap.dedent(
        """
        import sys
        from pathlib import Path
        from unittest.mock import patch

        from secdailybrief_social import cli
        from secdailybrief_social.modele import Composition

        etat = {}
        composition = Composition(
            texte="Post",
            poids=4,
            limite=300,
            nb_elements=1,
            avec_cvss=False,
            variante="stable",
        )
        with patch.object(cli, "_identifiants_bluesky", return_value=None):
            with patch.object(cli.bluesky, "publier") as publier:
                resultat = cli._executer_publication(
                    etat,
                    Path(sys.argv[1]),
                    "2026-12-19",
                    "bluesky",
                    composition,
                )
                entree = etat["journees"]["2026-12-19"]["bluesky"]
                if (
                    resultat != "incertain"
                    or entree.get("erreur") != "RuntimeError"
                    or entree.get("statut") != "incertain"
                    or publier.called
                ):
                    raise SystemExit(1)
        """
    )
    racine = Path(__file__).resolve().parents[1]
    environnement = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(racine / "src"),
    }
    if "SYSTEMROOT" in os.environ:
        environnement["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    execution = subprocess.run(
        [sys.executable, "-O", "-c", script, str(tmp_path / "publications.json")],
        capture_output=True,
        cwd=racine,
        env=environnement,
        text=True,
        check=False,
    )

    assert execution.returncode == 0, execution.stderr
