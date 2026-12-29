"""Client Discord : webhook officiel uniquement, charge sans mention, erreurs classées."""

from __future__ import annotations

import json
from http.client import IncompleteRead

import pytest

from secdailybrief_social import discord_api, redaction
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif
from secdailybrief_social.http_borne import ErreurReseau, Reponse

WEBHOOK = (
    "https://discord.com/api/webhooks/"
    + "123456789012345678"
    + "/"
    + "abcdefghijklmnopqrstuvwxyz"
    + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    + "0123456789_-"
)
TEXTE = "Today: 1 critical alert.\nDetails: https://example.org/p"


class TransportFactice:
    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.appels: list[tuple] = []

    def __call__(self, url, *, methode="GET", corps=None, en_tetes=None):
        self.appels.append((url, methode, corps, dict(en_tetes or {})))
        reponse = self.reponses.pop(0)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse


def test_publication_discord_heureuse():
    transport = TransportFactice(
        [Reponse(200, json.dumps({"id": "77", "content": TEXTE}).encode())]
    )
    publication = discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)
    assert publication.id == "77"
    assert len(transport.appels) == 1
    url, methode, corps, entetes = transport.appels[0]
    assert url == WEBHOOK + "?wait=true"
    assert methode == "POST"
    assert json.loads(corps) == {
        "content": TEXTE,
        "allowed_mentions": {"parse": []},
    }
    assert entetes["Content-Type"] == "application/json"
    assert "Authorization" not in entetes


def test_publication_discord_204_sans_corps_est_un_succes():
    transport = TransportFactice([Reponse(204, b"")])
    publication = discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)
    assert publication.id == ""


def test_webhook_discord_hors_domaine_officiel_refuse_avant_transport():
    transport = TransportFactice([])
    for webhook in (
        "https://discord.com.evil.example/api/webhooks/123456789/abcdefghijklmnopqrstuvwxyz",
        "http://discord.com/api/webhooks/123456789/abcdefghijklmnopqrstuvwxyz",
        "https://discord.com/api/webhooks/123456789/abcdefghijklmnopqrstuvwxyz?x=1",
        "https://discord.com:443/api/webhooks/123456789/abcdefghijklmnopqrstuvwxyz",
        "https://user:pass@discord.com/api/webhooks/123456789/abcdefghijklmnopqrstuvwxyz",
    ):
        with pytest.raises(RefusDefinitif, match="webhook"):
            discord_api.publier(webhook=webhook, texte=TEXTE, transport=transport)
    assert transport.appels == []


def test_discord_403_est_un_refus_definitif_sans_divulguer_l_url():
    transport = TransportFactice([Reponse(403, b'{"message":"Forbidden"}')])
    with pytest.raises(RefusDefinitif) as excinfo:
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)
    message = str(excinfo.value)
    assert "HTTP 403" in message
    assert "discord.com" not in message
    assert "abcdefghijklmnopqrstuvwxyz" not in message


def test_discord_429_est_definitif_donc_retentable():
    transport = TransportFactice([Reponse(429, b'{"message":"rate limited"}')])
    with pytest.raises(RefusDefinitif):
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)


def test_discord_500_et_panne_reseau_sont_incertains():
    for reponse in (Reponse(500, b"oups"), ErreurReseau("timeout")):
        transport = TransportFactice([reponse])
        with pytest.raises(IssueIncertaine) as excinfo:
            discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)
        assert "abcdefghijklmnopqrstuvwxyz" not in str(excinfo.value)


def test_reponse_200_sans_identifiant_est_incertaine():
    transport = TransportFactice([Reponse(200, b"{}")])
    with pytest.raises(IssueIncertaine):
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)


@pytest.mark.parametrize(
    "identifiant", ["abc", "12\n34", "1" * 21, "\ud800", "", None, 12]
)
def test_identifiant_discord_non_numerique_ou_hors_bornes_est_incertain(identifiant):
    transport = TransportFactice(
        [Reponse(200, json.dumps({"id": identifiant}).encode("utf-8"))]
    )
    with pytest.raises(IssueIncertaine, match="identifiant"):
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)


def test_reponse_200_illisible_apres_envoi_est_incertaine():
    transport = TransportFactice([Reponse(200, b"{pas du json")])
    with pytest.raises(IssueIncertaine):
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)


@pytest.mark.parametrize(
    "erreur", [IncompleteRead(b""), ValueError("transport"), OSError("transport")]
)
def test_erreur_de_transport_brute_est_incertaine(erreur):
    transport = TransportFactice([erreur])
    with pytest.raises(IssueIncertaine):
        discord_api.publier(webhook=WEBHOOK, texte=TEXTE, transport=transport)


def test_discord_texte_vide_ou_trop_long_refuse_avant_transport():
    transport = TransportFactice([])
    with pytest.raises(RefusDefinitif):
        discord_api.publier(webhook=WEBHOOK, texte="   ", transport=transport)
    with pytest.raises(RefusDefinitif):
        discord_api.publier(
            webhook=WEBHOOK, texte="x" * (redaction.LIMITE_DISCORD + 1), transport=transport
        )
    assert transport.appels == []


def test_discord_mesure_utf16_et_non_points_de_code():
    texte = "a" * (redaction.LIMITE_DISCORD - 1) + "😀"  # 1 999 unités + 2 unités
    assert len(texte) == redaction.LIMITE_DISCORD
    assert redaction.longueur_utf16(texte) == redaction.LIMITE_DISCORD + 1
    transport = TransportFactice([])
    with pytest.raises(RefusDefinitif):
        discord_api.publier(webhook=WEBHOOK, texte=texte, transport=transport)
    assert transport.appels == []
