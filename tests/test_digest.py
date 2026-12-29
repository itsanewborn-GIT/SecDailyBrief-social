"""Source unique : le dépôt social consomme le partage.json écrit par le moteur."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from secdailybrief_social import cli, lecture, redaction
from test_redaction import EXEMPLE_VALIDE

FIXTURE = Path(__file__).parent / "fixtures" / "partage-2026-12-19.json"

BLUESKY = "\n".join([
    "Today: 92 critical alerts / 412. Infra risk:",
    "- Barracuda ESG: actively exploited, logs erasable",
    "- Mitel MiCollab/MiVoice: actively exploited",
    "- Langflow: automatable RCE",
    "Details: https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html",
    "Code: github.com/itsanewborn-GIT/SecDailyBrief",
])


def _digest() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _avec_digest(donnees_19, digest=None, *, ensure_ascii=False) -> dict:
    texte = json.dumps(
        digest if digest is not None else _digest(), ensure_ascii=ensure_ascii
    )
    (donnees_19 / "partage.json").write_text(texte, encoding="utf-8")
    return _digest() if digest is None else digest


def _verifier_discord_et_telegram(compositions, journee):
    """Les deux reseaux larges sont presents sur les chemins digest et repli."""
    url = redaction.url_page(journee.date)
    assert set(compositions) == {"x", "bluesky", "discord", "telegram"}
    assert compositions["discord"] == redaction.texte_discord(journee, url)
    assert compositions["telegram"] == redaction.texte_telegram(journee, url)
    for reseau, limite in (
        ("discord", redaction.LIMITE_DISCORD),
        ("telegram", redaction.LIMITE_TELEGRAM),
    ):
        composition = compositions[reseau]
        assert composition.poids == redaction.longueur_utf16(composition.texte)
        assert composition.limite == limite
        assert composition.poids <= limite


def test_le_digest_du_moteur_donne_les_textes_du_19_decembre(donnees_19):
    _avec_digest(donnees_19)
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert compositions["x"].texte == EXEMPLE_VALIDE
    assert compositions["x"].poids == 253 and compositions["x"].limite == 280
    assert compositions["x"].variante == "complet"
    assert compositions["bluesky"].texte == BLUESKY
    assert compositions["bluesky"].poids == 295 and compositions["bluesky"].limite == 300
    assert "CVSS" not in compositions["bluesky"].texte
    _verifier_discord_et_telegram(compositions, journee)


def test_le_digest_donne_aussi_les_candidats_et_les_compteurs(donnees_19):
    _avec_digest(donnees_19)
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert [c.nom for c in journee.retenus] == [
        "Barracuda ESG", "Mitel MiCollab/MiVoice", "Langflow",
    ]
    assert len(journee.priorites) == 5
    assert (journee.total, journee.critiques, journee.importants, journee.cves) == (
        412, 92, 151, 205,
    )
    barracuda = journee.retenus[0]
    assert barracuda.cvss == 9.8 and barracuda.cvss is not None
    assert barracuda.exploitation_active is True
    assert barracuda.kev is True  # le catalogue KEV du jour couvre CVE-2026-111560
    assert barracuda.cves == ("CVE-2026-111560",)
    mitel = journee.retenus[1]
    assert set(mitel.cves) == {"CVE-2026-146868", "CVE-2026-146888"}
    assert mitel.cvss == 9.9


def test_le_texte_vient_du_digest_et_non_d_un_recalcul(donnees_19):
    digest = _digest()
    digest["textes"]["x"]["texte"] = "TEXTE DU MOTEUR, PAS RECALCULE"
    _avec_digest(donnees_19, digest)
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    composition = cli._compositions(journee)["x"]
    assert composition.texte == "TEXTE DU MOTEUR, PAS RECALCULE"
    assert composition.poids == len(composition.texte)
    assert composition.limite == 280


@pytest.mark.parametrize(
    ("reseau", "texte", "limite"),
    [
        ("x", "x" * 280, 280),
        ("bluesky", "b" * 300, 300),
    ],
)
def test_digest_accepte_les_bornes_mesurees(donnees_19, reseau, texte, limite):
    digest = _digest()
    digest["textes"][reseau]["texte"] = texte
    digest["textes"][reseau]["poids"] = 1
    digest["textes"][reseau]["limite"] = 1
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    mesure = (
        cli.redaction.poids_x if reseau == "x" else cli.redaction.longueur_bluesky
    )
    assert compositions[reseau].texte == texte
    assert compositions[reseau].poids == limite == mesure(texte)
    assert compositions[reseau].limite == limite


@pytest.mark.parametrize(
    ("reseau", "texte"),
    [
        ("x", "x" * 281),
        ("bluesky", "b" * 301),
    ],
)
def test_digest_hors_borne_replie_les_quatre_reseaux(donnees_19, reseau, texte):
    digest = _digest()
    digest["textes"][reseau]["texte"] = texte
    digest["textes"][reseau]["poids"] = 0
    digest["textes"][reseau]["limite"] = 1
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert compositions["x"] == cli.redaction.texte_x(
        journee, cli.redaction.url_page(journee.date)
    )
    assert compositions["bluesky"] == cli.redaction.texte_bluesky(
        journee, cli.redaction.url_page(journee.date)
    )
    _verifier_discord_et_telegram(compositions, journee)


@pytest.mark.parametrize(
    ("reseau", "cle", "valeur"),
    [
        ("x", "poids", "abc"),
        ("x", "limite", [1]),
        ("x", "nb_elements", "3.7"),
        ("x", "poids", 1.5),
        ("x", "poids", True),
        ("x", "poids", -1),
        ("x", "poids", 281),
        ("x", "limite", 9999),
        ("x", "limite", 0),
        ("x", "nb_elements", -1),
        ("x", "nb_elements", 4),
        ("x", "avec_cvss", "false"),
        ("x", "variante", 3),
        ("x", "variante", ""),
        ("x", "texte", ""),
        ("x", "texte", " "),
    ],
)
def test_metadonnees_digest_invalides_replient_les_quatre_reseaux(
    donnees_19, reseau, cle, valeur
):
    digest = _digest()
    digest["textes"][reseau][cle] = valeur
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert compositions["x"] == cli.redaction.texte_x(
        journee, cli.redaction.url_page(journee.date)
    )
    assert compositions["bluesky"] == cli.redaction.texte_bluesky(
        journee, cli.redaction.url_page(journee.date)
    )
    _verifier_discord_et_telegram(compositions, journee)


def test_digest_invalide_un_bloc_si_une_cle_est_absente(donnees_19):
    digest = _digest()
    del digest["textes"]["bluesky"]["variante"]
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is not None
    assert (journee.total, journee.critiques, journee.importants, journee.cves) == (
        412, 92, 151, 205,
    )
    assert [c.nom for c in journee.retenus] == [
        "Barracuda ESG", "Mitel MiCollab/MiVoice", "Langflow",
    ]
    compositions = cli._compositions(journee)
    assert compositions["x"] == cli.redaction.texte_x(
        journee, cli.redaction.url_page(journee.date)
    )
    assert compositions["bluesky"] == cli.redaction.texte_bluesky(
        journee, cli.redaction.url_page(journee.date)
    )
    _verifier_discord_et_telegram(compositions, journee)


@pytest.mark.parametrize(
    ("reseau", "cle"),
    [("x", "texte"), ("bluesky", "texte"), ("x", "variante")],
)
def test_digest_surrogate_isole_replie_sans_exception(donnees_19, reseau, cle, monkeypatch):
    digest = _digest()
    digest["textes"][reseau][cle] = "\ud800"
    _avec_digest(donnees_19, digest, ensure_ascii=True)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    compositions = cli._compositions(journee)
    assert compositions["x"] == cli.redaction.texte_x(
        journee, cli.redaction.url_page(journee.date)
    )
    assert compositions["bluesky"] == cli.redaction.texte_bluesky(
        journee, cli.redaction.url_page(journee.date)
    )
    _verifier_discord_et_telegram(compositions, journee)

    def aucun_appel_reseau(**kwargs):
        raise AssertionError("aucun transport ne doit être tenté")

    monkeypatch.setattr(cli.x_api, "publier", aucun_appel_reseau)
    monkeypatch.setattr(cli.bluesky, "publier", aucun_appel_reseau)
    monkeypatch.setattr(cli, "_jeton_x", lambda: "")
    from secdailybrief_social.modele import Composition

    texte = "\ud800" if cle == "texte" else "valid text"
    composition = Composition(
        texte=texte,
        poids=0,
        limite=cli.redaction.LIMITE_X,
        nb_elements=0,
        avec_cvss=False,
        variante="\ud800" if cle == "variante" else "valid",
    )
    resultat = cli._executer_publication(
        {}, donnees_19 / "state.json", "2026-12-19", reseau, composition
    )
    assert resultat == "refuse"


@pytest.mark.parametrize("collection", ["priorites", "retenus"])
@pytest.mark.parametrize("champ", ["titre", "nom", "produit", "lien", "cves", "ttps"])
def test_surrogate_dans_candidat_du_digest_replie_vers_la_lecture_historique(
    donnees_19, collection, champ
):
    digest = _digest()
    candidat = digest[collection][0]
    candidat[champ] = ["\ud800"] if champ in ("cves", "ttps") else "\ud800"
    _avec_digest(donnees_19, digest, ensure_ascii=True)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    compositions = cli._compositions(journee)
    (donnees_19 / "partage.json").unlink()
    journee_historique = lecture.charger_journee(donnees_19, "2026-12-19")
    assert compositions == cli._compositions(journee_historique)


@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("cvss", float("nan")),
        ("cvss", float("inf")),
        ("cvss", float("-inf")),
        ("epss", float("nan")),
        ("epss", float("inf")),
        ("epss", float("-inf")),
        ("cvss", 10**400),
        ("epss", 10**400),
    ],
)
@pytest.mark.parametrize("collection", ["priorites", "retenus"])
def test_score_digest_non_fini_ou_trop_grand_replie_vers_historique(
    donnees_19, collection, champ, valeur
):
    digest = _digest()
    digest[collection][0][champ] = valeur
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    compositions = cli._compositions(journee)
    (donnees_19 / "partage.json").unlink()
    journee_historique = lecture.charger_journee(donnees_19, "2026-12-19")
    assert compositions == cli._compositions(journee_historique)
    assert all(
        re.search(r"\b(?:nan|-?inf)\b", composition.texte.lower()) is None
        for composition in compositions.values()
    )


@pytest.mark.parametrize("collection", ["priorites", "retenus"])
@pytest.mark.parametrize(
    ("champ", "valeur"),
    [
        ("cvss", True),
        ("cvss", "9.8"),
        ("epss", True),
        ("epss", "9.8"),
    ],
)
def test_score_digest_non_numerique_replie_vers_historique(
    donnees_19, collection, champ, valeur
):
    digest = _digest()
    digest[collection][0][champ] = valeur
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    compositions = cli._compositions(journee)
    (donnees_19 / "partage.json").unlink()
    journee_historique = lecture.charger_journee(donnees_19, "2026-12-19")
    assert compositions == cli._compositions(journee_historique)


def test_candidat_surrogate_ne_bloque_pas_build_ni_apercu(donnees_19, tmp_path, capsys):
    digest = _digest()
    digest["retenus"][0]["nom"] = "\ud800"
    digest["textes"] = {}
    _avec_digest(donnees_19, digest, ensure_ascii=True)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    compositions = cli._compositions(journee)
    assert compositions["x"].texte.encode("utf-8")
    assert compositions["bluesky"].texte.encode("utf-8")

    class Args:
        donnees = str(donnees_19)
        sortie = str(tmp_path / "site")

    assert cli._build(Args(), journee) == 0
    assert cli._apercu(journee) == 0
    assert "Barracuda ESG" in capsys.readouterr().out
    for path in (tmp_path / "site" / "social").glob("*.txt"):
        path.read_text(encoding="utf-8").encode("utf-8")


def test_digest_bluesky_a_301_points_mesures_a_300_reste_valide(donnees_19):
    texte = "x" * 299 + "e\u0301"
    assert len(texte) == 301
    assert cli.redaction.longueur_bluesky(texte) == 300
    digest = _digest()
    digest["textes"]["bluesky"]["texte"] = texte
    _avec_digest(donnees_19, digest)

    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    composition = cli._compositions(journee)["bluesky"]
    assert composition.texte == texte
    assert composition.poids == 300
    assert composition.limite == 300


def test_build_necrit_pas_un_texte_digest_hors_borne(tmp_path, donnees_19):
    digest = _digest()
    digest["textes"]["x"]["texte"] = "INVALID DIGEST TEXT " + ("x" * 281)
    digest["textes"]["x"]["poids"] = 0
    digest["textes"]["x"]["limite"] = 1
    _avec_digest(donnees_19, digest)
    journee = lecture.charger_journee(donnees_19, "2026-12-19")

    class Args:
        donnees = str(donnees_19)
        sortie = str(tmp_path / "site")

    assert cli._build(Args(), journee) == 0
    fichier = tmp_path / "site" / "social" / "2026-12-19.x.txt"
    assert "INVALID DIGEST TEXT" not in fichier.read_text(encoding="utf-8")


def test_sans_digest_la_lecture_historique_fait_encore_le_meme_texte(donnees_19):
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    assert cli._compositions(journee)["x"].texte == EXEMPLE_VALIDE


def test_un_digest_d_un_autre_jour_ou_incomplet_est_ignore(donnees_19):
    digest = _digest()
    digest["date"] = "2026-12-18"
    _avec_digest(donnees_19, digest)
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None
    assert cli._compositions(journee)["x"].texte == EXEMPLE_VALIDE

    incomplet = _digest()
    incomplet["retenus"] = [{"nom": "x"}]  # candidat sans les champs attendus
    (donnees_19 / "partage.json").write_text(json.dumps(incomplet), encoding="utf-8")
    journee = lecture.charger_journee(donnees_19, "2026-12-19")
    assert journee.textes is None


def test_json_du_digest_est_serialisable_et_complet():
    digest = _digest()
    assert digest["version"] == 1 and digest["date"] == "2026-12-19"
    assert set(digest["textes"]) == {"x", "bluesky"}
    for reseau in ("x", "bluesky"):
        for cle in ("texte", "poids", "limite", "nb_elements", "avec_cvss", "variante"):
            assert cle in digest["textes"][reseau]
    json.dumps(digest, ensure_ascii=False)
