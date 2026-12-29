"""Client X : un seul POST /2/tweets, jeton Bearer, refus et issue incertaine."""

from __future__ import annotations

import json

import pytest

from secdailybrief_social import x_api
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif
from secdailybrief_social.http_borne import ErreurReseau, Reponse

TEXTE = "Aujourd'hui: 1 alerte critique / 2.\nDétails: https://example.org/p"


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


def test_publication_x_heureuse():
    transport = TransportFactice(
        [Reponse(201, json.dumps({"data": {"id": "42", "text": TEXTE}}).encode())]
    )
    publication = x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)
    assert publication.id == "42"
    assert len(transport.appels) == 1
    url, methode, corps, entetes = transport.appels[0]
    assert url == "https://api.x.com/2/tweets"
    assert methode == "POST"
    assert json.loads(corps) == {"text": TEXTE}
    assert entetes["Authorization"] == "Bearer jeton-secret"
    assert entetes["Content-Type"] == "application/json"


def test_x_403_est_un_refus_definitif():
    transport = TransportFactice(
        [Reponse(403, b'{"title":"Forbidden","type":"about:blank"}')]
    )
    with pytest.raises(RefusDefinitif) as excinfo:
        x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)
    message = str(excinfo.value)
    assert "HTTP 403" in message
    assert "jeton-secret" not in message


def test_x_500_est_incertain():
    transport = TransportFactice([Reponse(500, b"oups")])
    with pytest.raises(IssueIncertaine):
        x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)


def test_panne_reseau_est_incertaine():
    transport = TransportFactice([ErreurReseau("timeout")])
    with pytest.raises(IssueIncertaine):
        x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)


def test_reponse_200_sans_identifiant_est_incertaine():
    transport = TransportFactice([Reponse(200, b'{"data":{}}')])
    with pytest.raises(IssueIncertaine):
        x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)


def test_texte_vide_refuse_sans_appel():
    transport = TransportFactice([])
    with pytest.raises(RefusDefinitif):
        x_api.publier(jeton="jeton-secret", texte="   ", transport=transport)
    assert transport.appels == []


def test_texte_x_au_dela_de_la_limite_refuse_avant_transport():
    transport = TransportFactice([])
    with pytest.raises(RefusDefinitif):
        x_api.publier(jeton="jeton-secret", texte="x" * 281, transport=transport)
    assert transport.appels == []


def test_texte_x_pondere_refuse_les_caracteres_chinois_avant_transport():
    texte = chr(0x4E2D) * 141
    assert len(texte) == 141
    assert x_api.redaction.poids_x(texte) == 282
    transport = TransportFactice([])

    with pytest.raises(RefusDefinitif):
        x_api.publier(jeton="jeton-secret", texte=texte, transport=transport)

    assert transport.appels == []


def test_429_est_definitif_donc_retentable():
    transport = TransportFactice([Reponse(429, b'{"title":"Too Many Requests"}')])
    with pytest.raises(RefusDefinitif):
        x_api.publier(jeton="jeton-secret", texte=TEXTE, transport=transport)
