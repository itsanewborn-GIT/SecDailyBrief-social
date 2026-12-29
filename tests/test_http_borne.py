"""HTTP borné : HTTPS obligatoire, redirection refusée, lecture plafonnée, délai total."""

from __future__ import annotations

import io
import urllib.error

import pytest

from secdailybrief_social import http_borne


def test_http_en_clair_est_refuse_avant_tout_reseau():
    with pytest.raises(http_borne.ErreurReseau):
        http_borne.requete("http://example.org/x")


def test_le_handler_refuse_toute_redirection():
    with pytest.raises(http_borne.RedirectionRefusee):
        http_borne._SansRedirection().redirect_request(
            None, None, 302, "Found", {}, "https://ailleurs.example/"
        )


def test_louvreur_porte_le_refus_de_redirection(monkeypatch):
    vus = []

    class ReponseFactice:
        status = 200

        def read(self, taille):
            return b""

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class Ouvreur:
        def open(self, requete, timeout=None):
            return ReponseFactice()

    def faux_build(*gestionnaires):
        vus.extend(gestionnaires)
        return Ouvreur()

    monkeypatch.setattr(http_borne.urllib.request, "build_opener", faux_build)
    reponse = http_borne.requete("https://example.org/x")
    assert reponse.statut == 200
    assert any(isinstance(g, http_borne._SansRedirection) for g in vus)


def test_lecture_bornee_accepte_exactement_le_plafond():
    assert http_borne._lire_borne(io.BytesIO(b"x" * 10), 10, 5) == b"x" * 10


def test_lecture_bornee_refuse_un_octet_de_plus():
    with pytest.raises(http_borne.ReponseTropGrande):
        http_borne._lire_borne(io.BytesIO(b"x" * 11), 10, 5)


def test_le_delai_total_est_verifie_entre_deux_blocs(monkeypatch):
    horloge = iter([0.0, 0.0, 100.0])
    monkeypatch.setattr(http_borne.time, "monotonic", lambda: next(horloge))

    class Flux:
        def read(self, taille):
            return b"x"

    with pytest.raises(http_borne.ErreurReseau):
        http_borne._lire_borne(Flux(), 100, 5)


def test_une_erreur_http_est_rendue_avec_son_statut_et_un_corps_borne(monkeypatch):
    class Ouvreur:
        def open(self, requete, timeout=None):
            raise urllib.error.HTTPError(
                requete.full_url, 400, "Bad Request", {}, io.BytesIO(b'{"error":"InvalidToken"}')
            )

    monkeypatch.setattr(http_borne.urllib.request, "build_opener", lambda *a, **k: Ouvreur())
    reponse = http_borne.requete("https://example.org/x")
    assert reponse.statut == 400
    assert reponse.corps == b'{"error":"InvalidToken"}'


def test_une_erreur_http_trop_grande_nest_pas_lue_en_entier(monkeypatch):
    class Ouvreur:
        def open(self, requete, timeout=None):
            raise urllib.error.HTTPError(
                requete.full_url, 500, "Erreur", {}, io.BytesIO(b"x" * 100)
            )

    monkeypatch.setattr(http_borne.urllib.request, "build_opener", lambda *a, **k: Ouvreur())
    reponse = http_borne.requete("https://example.org/x", plafond=10)
    assert reponse.statut == 500
    assert reponse.corps == b""
