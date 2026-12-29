"""Client Telegram : jeton et conversation validés, erreurs classées sans secret."""

from __future__ import annotations

import json
from http.client import IncompleteRead

import pytest

from secdailybrief_social import redaction, telegram
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif
from secdailybrief_social.http_borne import ErreurReseau, Reponse

JETON = "123456789:" + "AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
CHAT = "-1001234567890"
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


def _reponse_ok(message_id: int = 88) -> Reponse:
    return Reponse(
        200,
        json.dumps({"ok": True, "result": {"message_id": message_id}}).encode(),
    )


def test_publication_telegram_heureuse():
    transport = TransportFactice([_reponse_ok()])
    publication = telegram.publier(
        jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport
    )
    assert publication.message_id == 88
    assert len(transport.appels) == 1
    url, methode, corps, entetes = transport.appels[0]
    assert url == f"https://api.telegram.org/bot{JETON}/sendMessage"
    assert methode == "POST"
    assert json.loads(corps) == {
        "chat_id": CHAT,
        "text": TEXTE,
        "disable_web_page_preview": False,
    }
    assert entetes["Content-Type"] == "application/json"


def test_telegram_refuse_un_jeton_ou_un_chat_invalide_avant_transport():
    transport = TransportFactice([])
    for jeton, chat in (
        ("mauvais", CHAT),
        ("123456789:abc", CHAT),
        (JETON + "/../x", CHAT),
        (JETON, "pas un chat"),
        (JETON, "@ab"),
        (JETON, "-12x"),
    ):
        with pytest.raises(RefusDefinitif, match="Telegram"):
            telegram.publier(jeton=jeton, chat=chat, texte=TEXTE, transport=transport)
    assert transport.appels == []


def test_telegram_403_et_429_sont_des_refus_definitifs():
    for statut in (400, 401, 403, 429):
        transport = TransportFactice([Reponse(statut, b'{"ok":false}')])
        with pytest.raises(RefusDefinitif) as excinfo:
            telegram.publier(jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport)
        message = str(excinfo.value)
        assert f"HTTP {statut}" in message
        assert JETON not in message


def test_telegram_500_et_panne_reseau_sont_incertains():
    for reponse in (Reponse(500, b"oups"), ErreurReseau("timeout")):
        transport = TransportFactice([reponse])
        with pytest.raises(IssueIncertaine) as excinfo:
            telegram.publier(jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport)
        assert JETON not in str(excinfo.value)


def test_telegram_reponse_200_sans_confirmation_ni_identifiant_est_incertaine():
    for corps in (
        b"{pas du json",
        b'{"ok": false}',
        b'{"ok": true, "result": {}}',
        b'{"ok": true, "result": {"message_id": true}}',
    ):
        transport = TransportFactice([Reponse(200, corps)])
        with pytest.raises(IssueIncertaine):
            telegram.publier(jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport)


@pytest.mark.parametrize("message_id", [-1, 0, 2**63, True, "88"])
def test_telegram_message_id_hors_bornes_ou_mal_type_est_incertain(message_id):
    transport = TransportFactice(
        [Reponse(200, json.dumps({"ok": True, "result": {"message_id": message_id}}).encode())]
    )
    with pytest.raises(IssueIncertaine, match="identifiant"):
        telegram.publier(jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport)


@pytest.mark.parametrize(
    "erreur", [IncompleteRead(b""), ValueError("transport"), OSError("transport")]
)
def test_erreur_de_transport_brute_est_incertaine(erreur):
    transport = TransportFactice([erreur])
    with pytest.raises(IssueIncertaine):
        telegram.publier(jeton=JETON, chat=CHAT, texte=TEXTE, transport=transport)


def test_telegram_texte_vide_ou_trop_long_refuse_avant_transport():
    transport = TransportFactice([])
    with pytest.raises(RefusDefinitif):
        telegram.publier(jeton=JETON, chat=CHAT, texte=" ", transport=transport)
    with pytest.raises(RefusDefinitif):
        telegram.publier(
            jeton=JETON,
            chat=CHAT,
            texte="x" * (redaction.LIMITE_TELEGRAM + 1),
            transport=transport,
        )
    assert transport.appels == []


def test_telegram_accepte_un_nom_de_canal_officiel():
    transport = TransportFactice([_reponse_ok(message_id=7)])
    publication = telegram.publier(
        jeton=JETON, chat="@mon_canal_public", texte=TEXTE, transport=transport
    )
    assert publication.message_id == 7
