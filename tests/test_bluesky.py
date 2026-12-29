"""Client Bluesky : session, facettes, clé du jour, idempotence, erreurs."""

from __future__ import annotations

import json
from urllib.parse import parse_qs, urlsplit

import pytest

from secdailybrief_social import bluesky
from secdailybrief_social.erreurs import IssueIncertaine, RefusDefinitif
from secdailybrief_social.http_borne import ErreurReseau, Reponse

TEXTE = (
    "Aujourd'hui: 1 alerte critique / 2.\n"
    "Détails: https://example.org/social/2026-12-19.html\n"
    "Code: github.com/itsanewborn-GIT/SecDailyBrief"
)
URI = "at://did:plc:test/app.bsky.feed.post/secdaily-2026-12-19"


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


def _session() -> Reponse:
    return Reponse(
        200, json.dumps({"did": "did:plc:test", "accessJwt": "jwt-secret"}).encode()
    )


def _absent() -> Reponse:
    return Reponse(400, json.dumps({"error": "RecordNotFound"}).encode())


def _put() -> Reponse:
    return Reponse(200, json.dumps({"uri": URI, "cid": "bafy-cid"}).encode())


def _publier(transport):
    return bluesky.publier(
        identifiant="moi.bsky.social",
        mot_de_passe_app="mot-de-passe-app",
        texte=TEXTE,
        jour="2026-12-19",
        transport=transport,
        horodatage="2026-12-19T18:00:00Z",
    )


def test_publication_neuve():
    transport = TransportFactice([_session(), _absent(), _put()])
    publication = _publier(transport)
    assert publication.deja_presente is False
    assert publication.uri == URI and publication.cid == "bafy-cid"
    assert len(transport.appels) == 3

    url, methode, corps, entetes = transport.appels[0]
    assert url == "https://bsky.social/xrpc/com.atproto.server.createSession"
    assert methode == "POST"
    assert json.loads(corps) == {
        "identifier": "moi.bsky.social",
        "password": "mot-de-passe-app",
    }
    assert "Authorization" not in entetes

    url, methode, corps, entetes = transport.appels[1]
    assert url.startswith("https://bsky.social/xrpc/com.atproto.repo.getRecord?")
    params = parse_qs(urlsplit(url).query)
    assert params["repo"] == ["did:plc:test"]
    assert params["collection"] == ["app.bsky.feed.post"]
    assert params["rkey"] == [bluesky.rkey("2026-12-19")]
    assert entetes["Authorization"] == "Bearer jwt-secret"

    url, methode, corps, entetes = transport.appels[2]
    assert url == "https://bsky.social/xrpc/com.atproto.repo.putRecord"
    assert entetes["Authorization"] == "Bearer jwt-secret"
    charge = json.loads(corps)
    assert charge["repo"] == "did:plc:test"
    assert charge["collection"] == "app.bsky.feed.post"
    assert charge["rkey"] == bluesky.rkey("2026-12-19")
    assert charge["validate"] is True
    record = charge["record"]
    assert record["$type"] == "app.bsky.feed.post"
    assert record["text"] == TEXTE
    assert record["langs"] == ["en"]
    assert record["createdAt"] == "2026-12-19T18:00:00Z"
    assert len(record["facets"]) == 2


def test_les_facettes_coupent_les_octets_exactement():
    octets = TEXTE.encode("utf-8")
    facets = bluesky.facettes(TEXTE)
    morceaux = [
        octets[f["index"]["byteStart"] : f["index"]["byteEnd"]].decode("utf-8") for f in facets
    ]
    assert morceaux == [
        "https://example.org/social/2026-12-19.html",
        "github.com/itsanewborn-GIT/SecDailyBrief",
    ]
    assert facets[0]["features"][0]["uri"] == "https://example.org/social/2026-12-19.html"
    assert facets[1]["features"][0]["uri"] == "https://github.com/itsanewborn-GIT/SecDailyBrief"
    assert facets[0]["features"][0]["$type"] == "app.bsky.richtext.facet#link"


def test_facette_decalee_par_les_accents():
    texte = "Détails: https://example.org/a"
    facet = bluesky.facettes(texte)[0]
    assert facet["index"]["byteStart"] == len("Détails: ".encode())
    assert texte.encode("utf-8")[facet["index"]["byteStart"] : facet["index"]["byteEnd"]] == (
        b"https://example.org/a"
    )


def test_enregistrement_deja_present_identique_ne_reecrit_rien():
    existant = Reponse(
        200,
        json.dumps({"uri": URI, "cid": "bafy-cid", "value": {"text": TEXTE}}).encode(),
    )
    transport = TransportFactice([_session(), existant])
    publication = _publier(transport)
    assert publication.deja_presente is True
    assert len(transport.appels) == 2  # pas de putRecord


def test_enregistrement_existant_avec_autre_texte_est_refuse():
    existant = Reponse(
        200,
        json.dumps({"uri": URI, "cid": "bafy-cid", "value": {"text": "un autre texte"}}).encode(),
    )
    transport = TransportFactice([_session(), existant])
    with pytest.raises(RefusDefinitif) as excinfo:
        _publier(transport)
    assert len(transport.appels) == 2  # pas d'écrasement
    assert "autre texte" in str(excinfo.value)


def test_put_record_500_est_incertain():
    transport = TransportFactice(
        [_session(), _absent(), Reponse(500, b'{"error":"InternalServerError"}')]
    )
    with pytest.raises(IssueIncertaine):
        _publier(transport)


def test_put_record_400_est_un_refus_definitif():
    transport = TransportFactice(
        [_session(), _absent(), Reponse(400, b'{"error":"InvalidRecord"}')]
    )
    with pytest.raises(RefusDefinitif):
        _publier(transport)


def test_panne_reseau_pendant_put_est_incertaine():
    transport = TransportFactice([_session(), _absent(), ErreurReseau("timeout")])
    with pytest.raises(IssueIncertaine):
        _publier(transport)


def test_panne_reseau_a_la_session_est_definitive():
    transport = TransportFactice([ErreurReseau("timeout")])
    with pytest.raises(RefusDefinitif):
        _publier(transport)


def test_identifiants_refuses_ne_fuient_pas():
    transport = TransportFactice([Reponse(401, b'{"error":"AuthenticationRequired"}')])
    with pytest.raises(RefusDefinitif) as excinfo:
        _publier(transport)
    message = str(excinfo.value)
    assert "mot-de-passe-app" not in message
    assert "jwt-secret" not in message
    assert "AuthenticationRequired" in message


def test_get_record_200_sans_uri_est_refuse():
    existant = Reponse(
        200, json.dumps({"value": {"text": TEXTE}}).encode()
    )
    transport = TransportFactice([_session(), existant])
    with pytest.raises(RefusDefinitif):
        _publier(transport)


def test_cle_du_jour_est_un_tid_valide_et_deterministe():
    """Le PDS exige un TID : « secdaily-2026-12-19 » était refusé (HTTP 400)."""
    import re

    motif = re.compile(r"^[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}$")
    cle = bluesky.rkey("2026-12-19")
    assert motif.match(cle), cle
    assert len(cle) == 13 and cle == cle.lower()
    assert cle == bluesky.rkey("2026-12-19")          # déterministe
    assert cle != bluesky.rkey("2026-12-20")          # un autre jour, un autre TID
    assert cle != bluesky.rkey("alerte-2026-12-19-CVE-2026-107811")
    assert not motif.match("secdaily-2026-12-19")     # l'ancienne clé était invalide
    assert motif.match(bluesky.rkey("alerte-2026-12-19-CVE-2026-107811"))


def test_texte_au_dela_de_300_caracteres_refuse_avant_reseau():
    transport = TransportFactice([])
    with pytest.raises(ValueError):
        bluesky.publier(
            identifiant="moi.bsky.social",
            mot_de_passe_app="x",
            texte="x" * 301,
            jour="2026-12-19",
            transport=transport,
        )
    assert transport.appels == []


def test_publieur_bluesky_utilise_la_mesure_nfc_partagee():
    texte = "x" * 299 + "e\u0301"
    assert len(texte) == 301
    assert bluesky.redaction.longueur_bluesky(texte) == 300
    transport = TransportFactice([_session(), _absent(), _put()])

    bluesky.publier(
        identifiant="moi.bsky.social",
        mot_de_passe_app="x",
        texte=texte,
        jour="2026-12-19",
        transport=transport,
    )

    assert len(transport.appels) == 3


def test_un_corps_d_erreur_n_est_jamais_recopie_dans_le_message():
    transport = TransportFactice(
        [_session(), Reponse(500, b"<html>mot-de-passe-app jwt-secret</html>")]
    )
    with pytest.raises(RefusDefinitif) as excinfo:
        _publier(transport)
    message = str(excinfo.value)
    assert "jwt-secret" not in message
    assert "mot-de-passe-app" not in message
    assert "HTTP 500" in message
