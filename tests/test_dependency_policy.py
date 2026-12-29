"""Vérifie les épingles et la syntaxe des sources et verrous de build/CI.

Les extras et marqueurs d'environnement sont hors périmètre et refusés. Ce test ne calcule
pas la fermeture transitive ni ne repère une entrée supplémentaire qui reste syntaxiquement
valide ; l'installation CI avec ``pip install --require-hashes`` est un contrôle distinct.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

import pytest
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

RACINE = Path(__file__).resolve().parents[1]
EMPREINTE_SHA256 = re.compile(
    r"^[ \t]+--hash=sha256:[0-9a-f]{64}(?:[ \t]+\\)?[ \t]*$", re.IGNORECASE
)
EMPREINTE_TEST = "a" * 64


def _epingler(texte: str, origine: str, problemes: list[str]) -> tuple[str, str] | None:
    try:
        requirement = Requirement(texte)
    except InvalidRequirement:
        problemes.append(f"{origine}: exigence invalide {texte!r}")
        return None

    if requirement.url is not None:
        problemes.append(f"{origine}: URL de dépendance interdite: {texte!r}")
        return None
    if requirement.extras:
        problemes.append(f"{origine}: extras interdits: {texte!r}")
    if requirement.marker is not None:
        problemes.append(f"{origine}: marqueur d'environnement interdit: {texte!r}")

    separateurs = list(requirement.specifier)
    if (
        len(separateurs) != 1
        or separateurs[0].operator != "=="
        or "*" in separateurs[0].version
    ):
        problemes.append(f"{origine}: version non exacte pour {requirement.name}: {texte!r}")
        return None

    return canonicalize_name(requirement.name), str(Version(separateurs[0].version))


def _option_interdite(ligne: str) -> bool:
    nom = re.split(r"[=\s]", ligne, maxsplit=1)[0].lower()
    return nom in {"--extra-index-url", "--index-url", "--find-links", "--trusted-host"}


def _editable_interdit(ligne: str) -> bool:
    return ligne == "-e" or ligne.startswith(("-e ", "-e\t", "-e=", "--editable"))


def _lire_source(chemin: Path, problemes: list[str]) -> set[tuple[str, str]]:
    if not chemin.is_file():
        problemes.append(f"source absente: {chemin.name}")
        return set()

    exigences = set()
    for numero, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), start=1):
        texte = ligne.strip()
        if not texte or texte.startswith("#"):
            continue
        origine = f"{chemin.name}:{numero}"
        if ligne[0].isspace():
            problemes.append(f"{origine}: ligne indentee inattendue")
            continue
        if _editable_interdit(texte):
            problemes.append(f"{origine}: exigence editable interdite")
            continue
        if _option_interdite(texte):
            problemes.append(f"{origine}: option d'installation interdite")
            continue
        if texte.startswith("-"):
            problemes.append(f"{origine}: option ou inclusion d'installation interdite")
            continue
        pin = _epingler(texte, origine, problemes)
        if pin is not None:
            exigences.add(pin)
    return exigences


@dataclass(frozen=True)
class _EntreeVerrou:
    pin: tuple[str, str]
    ligne: int
    empreintes: int


def _finaliser_entree(
    entree: _EntreeVerrou | None,
    origine: str,
    entrees: list[_EntreeVerrou],
    vues: set[tuple[str, str]],
    problemes: list[str],
) -> None:
    if entree is None:
        return
    entrees.append(entree)
    if entree.pin in vues:
        problemes.append(
            f"{origine}:{entree.ligne}: bloc duplique (doublon) pour "
            f"{entree.pin[0]}=={entree.pin[1]}"
        )
    vues.add(entree.pin)
    if entree.empreintes == 0:
        problemes.append(
            f"{origine}:{entree.ligne}: {entree.pin[0]}=={entree.pin[1]} sans empreinte SHA-256"
        )


def _lire_verrou_texte(
    contenu: str, origine: str, problemes: list[str]
) -> list[_EntreeVerrou]:
    entrees: list[_EntreeVerrou] = []
    vues: set[tuple[str, str]] = set()
    entree: _EntreeVerrou | None = None

    for numero, ligne in enumerate(contenu.splitlines(), start=1):
        texte = ligne.strip()
        if not texte or texte.startswith("#"):
            continue
        if EMPREINTE_SHA256.fullmatch(ligne):
            if entree is None:
                problemes.append(f"{origine}:{numero}: empreinte SHA-256 hors d'un bloc")
            else:
                entree = _EntreeVerrou(entree.pin, entree.ligne, entree.empreintes + 1)
            continue
        if texte.lower().startswith("--hash"):
            problemes.append(f"{origine}:{numero}: empreinte SHA-256 invalide")
            continue
        if ligne[0].isspace():
            problemes.append(f"{origine}:{numero}: ligne indentee inattendue")
            continue
        if _editable_interdit(texte):
            problemes.append(f"{origine}:{numero}: exigence editable interdite")
            continue
        if _option_interdite(texte):
            problemes.append(f"{origine}:{numero}: option d'installation interdite")
            continue
        if texte.startswith("-"):
            problemes.append(f"{origine}:{numero}: option ou inclusion d'installation interdite")
            continue

        _finaliser_entree(entree, origine, entrees, vues, problemes)
        exigence = ligne.rstrip()
        if exigence.endswith("\\"):
            exigence = exigence[:-1].rstrip()
        pin = _epingler(exigence, f"{origine}:{numero}", problemes)
        entree = _EntreeVerrou(pin, numero, 0) if pin is not None else None

    _finaliser_entree(entree, origine, entrees, vues, problemes)
    return entrees


def _lire_verrou(chemin: Path, problemes: list[str]) -> set[tuple[str, str]]:
    if not chemin.is_file():
        problemes.append(f"verrou absent: {chemin.name}")
        return set()

    entrees = _lire_verrou_texte(
        chemin.read_text(encoding="utf-8"), chemin.name, problemes
    )
    return {entree.pin for entree in entrees}


def _verifier_couverture(
    exigences: list[str],
    origine: str,
    source: set[tuple[str, str]],
    verrou: set[tuple[str, str]],
    problemes: list[str],
) -> None:
    for texte in exigences:
        pin = _epingler(texte, origine, problemes)
        if pin is None:
            continue
        if pin not in source:
            problemes.append(f"{origine}: {texte!r} absent de sa source .in")
        if pin not in verrou:
            problemes.append(f"{origine}: {texte!r} absent du verrou haché")


def test_build_ci_et_outils_securite_sont_exactement_epingles_et_haches() -> None:
    problemes: list[str] = []
    configuration = tomllib.loads((RACINE / "pyproject.toml").read_text(encoding="utf-8"))
    build = configuration["build-system"]["requires"]
    projet = configuration["project"]
    ci = projet.get("dependencies", []) + projet.get("optional-dependencies", {}).get("dev", [])

    source_build = _lire_source(RACINE / "requirements-build.in", problemes)
    source_ci = _lire_source(RACINE / "requirements-ci.in", problemes)
    source_securite = _lire_source(RACINE / "requirements-security.in", problemes)
    verrou_build = _lire_verrou(RACINE / "requirements-build.lock", problemes)
    verrou_ci = _lire_verrou(RACINE / "requirements-ci.lock", problemes)
    verrou_securite = _lire_verrou(RACINE / "requirements-security.lock", problemes)

    _verifier_couverture(build, "build-system.requires", source_build, verrou_build, problemes)
    _verifier_couverture(ci, "project.dependencies/dev", source_ci, verrou_ci, problemes)
    _verifier_couverture(
        [f"{nom}=={version}" for nom, version in source_securite],
        "requirements-security.in",
        source_securite,
        verrou_securite,
        problemes,
    )
    _verifier_couverture(
        [f"{nom}=={version}" for nom, version in source_build],
        "requirements-build.in",
        source_build,
        verrou_build,
        problemes,
    )
    _verifier_couverture(
        [f"{nom}=={version}" for nom, version in source_ci],
        "requirements-ci.in",
        source_ci,
        verrou_ci,
        problemes,
    )

    assert not problemes, "\n".join(problemes)


def _problemes_verrou(tmp_path: Path, contenu: str) -> list[str]:
    chemin = tmp_path / "requirements.lock"
    chemin.write_text(contenu, encoding="utf-8")
    problemes: list[str] = []
    _lire_verrou(chemin, problemes)
    return problemes


def test_verrou_nominal_accepte_les_entrees_hachees_et_commentaires(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"direct==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n"
        f"transitif==2.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n"
        "    # via direct\n",
    )

    assert not problemes


def test_hash_dans_un_commentaire_ne_compte_pas(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"paquet==1.0 \\\n    # --hash=sha256:{EMPREINTE_TEST}\n",
    )

    assert any("sans empreinte SHA-256" in probleme for probleme in problemes)


def test_toute_entree_transitive_du_verrou_doit_avoir_un_hash(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"direct==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n"
        "transitif==2.0\n",
    )

    assert any("transitif==2.0" in probleme and "sans empreinte SHA-256" in probleme
               for probleme in problemes)


def test_bloc_duplique_refuse_meme_si_un_bloc_est_hache(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"paquet==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n"
        "paquet==1.0\n",
    )

    assert any("doublon" in probleme for probleme in problemes)


@pytest.mark.parametrize(
    "option",
    [
        "--extra-index-url https://packages.example.invalid/simple",
        "--index-url https://packages.example.invalid/simple",
        "--find-links https://packages.example.invalid/wheels",
        "--trusted-host packages.example.invalid",
    ],
)
def test_verrou_refuse_les_options_d_installation(tmp_path: Path, option: str) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"{option}\npaquet==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n",
    )

    assert any("option d'installation interdite" in probleme for probleme in problemes)


@pytest.mark.parametrize(
    "ligne",
    [
        "-e .",
        "-e git+https://example.invalid/pkg.git#egg=paquet",
        "--editable=https://example.invalid/pkg.whl",
    ],
)
def test_verrou_refuse_les_exigences_editables(tmp_path: Path, ligne: str) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"{ligne}\npaquet==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n",
    )

    assert any("editable" in probleme for probleme in problemes)


def test_verrou_refuse_les_urls_directes(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        "paquet @ https://example.invalid/paquet.whl\n",
    )

    assert any("URL" in probleme for probleme in problemes)


def test_verrou_refuse_les_exigences_indentees_non_reconnues(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"paquet==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST}\n"
        "    transitif==2.0\n",
    )

    assert any("ligne indentee inattendue" in probleme for probleme in problemes)


@pytest.mark.parametrize(
    ("exigence", "terme"),
    [
        ("paquet[crypto]==1.0", "extra"),
        ('paquet==1.0; python_version < "3.13"', "marqueur"),
    ],
)
def test_verrou_refuse_extras_et_marqueurs(
    tmp_path: Path, exigence: str, terme: str
) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"{exigence} \\\n    --hash=sha256:{EMPREINTE_TEST}\n",
    )

    assert any(terme in probleme for probleme in problemes)


def test_verrou_refuse_une_ligne_hash_invalide(tmp_path: Path) -> None:
    problemes = _problemes_verrou(
        tmp_path,
        f"paquet==1.0 \\\n    --hash=sha256:{EMPREINTE_TEST[:-1]}\n",
    )

    assert any("empreinte SHA-256 invalide" in probleme for probleme in problemes)


@pytest.mark.parametrize(
    ("ligne", "terme"),
    [
        ("--extra-index-url https://packages.example.invalid/simple", "option"),
        ("--index-url https://packages.example.invalid/simple", "option"),
        ("--find-links https://packages.example.invalid/wheels", "option"),
        ("--trusted-host packages.example.invalid", "option"),
        ("-e .", "editable"),
        ("paquet @ https://example.invalid/paquet.whl", "URL"),
        ("paquet[crypto]==1.0", "extra"),
        ('paquet==1.0; python_version < "3.13"', "marqueur"),
        ("    paquet==1.0", "indentee"),
    ],
)
def test_source_refuse_les_options_et_exigences_hors_perimetre(
    tmp_path: Path, ligne: str, terme: str
) -> None:
    chemin = tmp_path / "requirements.in"
    chemin.write_text(ligne + "\n", encoding="utf-8")
    problemes: list[str] = []

    _lire_source(chemin, problemes)

    assert any(terme in probleme for probleme in problemes)
