"""Publication des pages dans le clone gh-pages : copie, commit, push, erreurs."""

from __future__ import annotations

import subprocess

import pytest

from secdailybrief_social import page, pages


def _git(depot, *arguments, check=True):
    resultat = subprocess.run(
        ["git", "-C", str(depot), *arguments], capture_output=True, text=True, check=False
    )
    if check and resultat.returncode != 0:
        raise AssertionError(f"git {arguments}: {resultat.stderr}")
    return resultat


@pytest.fixture
def pages_repo(tmp_path):
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(origin)], check=True)
    depot = tmp_path / "pages"
    subprocess.run(["git", "init", "-q", "-b", "gh-pages", str(depot)], check=True)
    _git(depot, "config", "user.name", "Test")
    _git(depot, "config", "user.email", "test@example.org")
    (depot / "README.md").write_text("pages\n", encoding="utf-8")
    _git(depot, "add", "README.md")
    _git(depot, "commit", "-q", "-m", "init")
    _git(depot, "remote", "add", "origin", str(origin))
    _git(depot, "push", "-q", "-u", "origin", "gh-pages")
    return depot, origin


def _site(tmp_path):
    site = tmp_path / "site" / "social"
    site.mkdir(parents=True)
    (site / "2026-12-19.html").write_text("<html>page</html>\n", encoding="utf-8")
    (site / "index.html").write_text("<html>index</html>\n", encoding="utf-8")
    return tmp_path / "site"


def _arbre_distant(origin):
    return subprocess.run(
        ["git", "--git-dir", str(origin), "ls-tree", "-r", "--name-only", "gh-pages"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()


def test_publier_copie_commite_pousse(tmp_path, pages_repo):
    depot, origin = pages_repo
    site = _site(tmp_path)
    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    assert (depot / "social" / "2026-12-19.html").read_text(encoding="utf-8") == (
        "<html>page</html>\n"
    )
    assert (depot / "social" / "index.html").is_file()
    assert (depot / ".nojekyll").is_file()
    arbre = subprocess.run(
        ["git", "--git-dir", str(origin), "ls-tree", "-r", "--name-only", "gh-pages"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "social/2026-12-19.html" in arbre
    assert "social/index.html" in arbre
    assert ".nojekyll" in arbre


def test_deuxieme_passage_ne_commite_rien(tmp_path, pages_repo):
    depot, _ = pages_repo
    site = _site(tmp_path)
    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    tete = _git(depot, "rev-parse", "HEAD").stdout
    assert pages.publier_page(site, "2026-12-19", depot) == "rien de neuf"
    assert _git(depot, "rev-parse", "HEAD").stdout == tete


def test_page_absente_leve(tmp_path, pages_repo):
    depot, _ = pages_repo
    site = _site(tmp_path)
    with pytest.raises(pages.ErreurPages):
        pages.publier_page(site, "2026-12-20", depot)


def test_depot_sans_git_leve(tmp_path):
    site = _site(tmp_path)
    with pytest.raises(pages.ErreurPages):
        pages.publier_page(site, "2026-12-19", tmp_path / "pas-un-depot")


def test_mauvaise_branche_leve(tmp_path):
    depot = tmp_path / "pages"
    subprocess.run(["git", "init", "-q", "-b", "main", str(depot)], check=True)
    site = _site(tmp_path)
    with pytest.raises(pages.ErreurPages):
        pages.publier_page(site, "2026-12-19", depot)


def test_sans_pousser_la_page_reste_locale(tmp_path, pages_repo):
    depot, origin = pages_repo
    site = _site(tmp_path)
    assert pages.publier_page(site, "2026-12-19", depot, pousser=False) == "locale (non poussée)"
    assert (depot / "social" / "2026-12-19.html").is_file()
    arbre = subprocess.run(
        ["git", "--git-dir", str(origin), "ls-tree", "-r", "--name-only", "gh-pages"],
        capture_output=True, text=True, check=True,
    ).stdout
    assert "social/2026-12-19.html" not in arbre


def test_les_hooks_git_ne_voient_pas_les_secrets_de_publication(
    tmp_path, pages_repo, monkeypatch
):
    depot, _ = pages_repo
    site = _site(tmp_path)
    temoin = tmp_path / "environnement-hook.txt"
    hook = depot / ".git" / "hooks" / "pre-commit"
    hook.write_text('#!/bin/sh\nenv > "$SECD_TEST_HOOK"\n', encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    monkeypatch.setenv("SECD_TEST_HOOK", str(temoin))
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "identifiant-temoin")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "secret-bluesky-sentinelle")
    monkeypatch.setenv("SECD_SOCIAL_X_TOKEN", "secret-x-sentinelle")

    assert pages.publier_page(site, "2026-12-19", depot, pousser=False) == "locale (non poussée)"

    environnement_du_hook = temoin.read_text(encoding="utf-8", errors="replace")
    assert "SECD_TEST_HOOK=" in environnement_du_hook
    for variable in (
        "SECD_SOCIAL_BLUESKY_IDENTIFIER",
        "SECD_SOCIAL_BLUESKY_APP_PASSWORD",
        "SECD_SOCIAL_X_TOKEN",
    ):
        assert variable not in environnement_du_hook
    assert "secret-bluesky-sentinelle" not in environnement_du_hook
    assert "secret-x-sentinelle" not in environnement_du_hook


def test_quotidien_pousse_la_page_puis_publie_bluesky(tmp_path, pages_repo, donnees_19,
                                                       monkeypatch, capsys):
    from secdailybrief_social import bluesky, cli

    depot, origin = pages_repo
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_IDENTIFIER", "moi.bsky.social")
    monkeypatch.setenv("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "app-password")
    monkeypatch.delenv("SECD_SOCIAL_X_TOKEN", raising=False)
    appels = []

    def faux(**kwargs):
        appels.append(kwargs)
        return bluesky.Publication(uri="at://x/y/z", cid="cid", deja_presente=False)

    monkeypatch.setattr(cli.bluesky, "publier", faux)
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "--pages", str(depot), "quotidien",
    ]
    assert cli.main(args) == 0
    assert (depot / "social" / "2026-12-19.html").is_file()
    assert len(appels) == 1
    assert appels[0]["texte"].startswith("Today: 92 critical alerts / 412. Infra risk:")
    assert cli.main(args) == 0
    assert len(appels) == 1
    assert "rien de neuf" in capsys.readouterr().out


def test_un_echec_de_push_est_rejoue_au_passage_suivant(
    tmp_path, pages_repo, monkeypatch
):
    depot, origin = pages_repo
    site = _site(tmp_path)
    vrai_git = pages._git
    echecs = [1]

    def git_avec_echec(depot_arg, *arguments, **kwargs):
        if arguments and arguments[0] == "push" and echecs[0]:
            echecs[0] -= 1
            return subprocess.CompletedProcess(["git", *arguments], 1, "", "panne simulee")
        return vrai_git(depot_arg, *arguments, **kwargs)

    monkeypatch.setattr(pages, "_git", git_avec_echec)
    with pytest.raises(pages.ErreurPages):
        pages.publier_page(site, "2026-12-19", depot)
    assert "social/2026-12-19.html" not in _arbre_distant(origin)

    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    assert "social/2026-12-19.html" in _arbre_distant(origin)


def test_un_clone_simplement_en_retard_est_avance_avant_de_publier(
    tmp_path, pages_repo
):
    depot, origin = pages_repo
    site = _site(tmp_path)
    (site / "social" / "index.html").write_text(
        page.produire_index(["2026-12-19"]), encoding="utf-8")
    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    autre = tmp_path / "autre"
    subprocess.run(
        ["git", "clone", "-q", "-b", "gh-pages", str(origin), str(autre)], check=True
    )
    _git(autre, "config", "user.name", "Test")
    _git(autre, "config", "user.email", "test@example.org")
    (autre / "README.md").write_text("avance distante\n", encoding="utf-8")
    _git(autre, "add", "README.md")
    _git(autre, "commit", "-q", "-m", "avance distante")
    _git(autre, "push", "-q", "origin", "gh-pages")

    assert pages.publier_page(site, "2026-12-19", depot) == "rien de neuf"
    assert _git(depot, "rev-parse", "HEAD").stdout == _git(autre, "rev-parse", "HEAD").stdout


def test_un_clone_en_retard_recupere_les_pages_distantes_dans_l_index(
    tmp_path, pages_repo
):
    depot, origin = pages_repo
    site = _site(tmp_path)
    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    autre = tmp_path / "autre"
    subprocess.run(
        ["git", "clone", "-q", "-b", "gh-pages", str(origin), str(autre)], check=True
    )
    _git(autre, "config", "user.name", "Test")
    _git(autre, "config", "user.email", "test@example.org")
    (autre / "social").mkdir(parents=True, exist_ok=True)
    (autre / "social" / "2026-12-18.html").write_text(
        "<html>page distante</html>\n", encoding="utf-8")
    _git(autre, "add", "social/2026-12-18.html")
    _git(autre, "commit", "-q", "-m", "page distante")
    _git(autre, "push", "-q", "origin", "gh-pages")

    assert pages.publier_page(site, "2026-12-19", depot) == "publiée"
    index = (depot / "social" / "index.html").read_text(encoding="utf-8")
    assert "./2026-12-18.html" in index
    assert "./2026-12-19.html" in index


def test_un_conflit_distant_ne_declare_pas_rien_de_neuf(
    tmp_path, pages_repo, monkeypatch
):
    depot, origin = pages_repo
    site = _site(tmp_path)
    autre = tmp_path / "autre"
    subprocess.run(
        ["git", "clone", "-q", "-b", "gh-pages", str(origin), str(autre)], check=True
    )
    _git(autre, "config", "user.name", "Test")
    _git(autre, "config", "user.email", "test@example.org")
    vrai_git = pages._git
    echecs = [1]

    def git_avec_echec(depot_arg, *arguments, **kwargs):
        if arguments and arguments[0] == "push" and echecs[0]:
            echecs[0] -= 1
            return subprocess.CompletedProcess(["git", *arguments], 1, "", "panne simulee")
        return vrai_git(depot_arg, *arguments, **kwargs)

    monkeypatch.setattr(pages, "_git", git_avec_echec)
    with pytest.raises(pages.ErreurPages):
        pages.publier_page(site, "2026-12-19", depot)

    (autre / "README.md").write_text("avance distante\n", encoding="utf-8")
    _git(autre, "add", "README.md")
    _git(autre, "commit", "-q", "-m", "avance distante")
    _git(autre, "push", "-q", "origin", "gh-pages")

    tete_distante = _git(autre, "rev-parse", "HEAD").stdout.strip()
    with pytest.raises(pages.ErreurPages, match="git push gh-pages"):
        pages.publier_page(site, "2026-12-19", depot)
    assert "social/2026-12-19.html" not in _arbre_distant(origin)
    assert _git(autre, "rev-parse", "HEAD").stdout.strip() == tete_distante
    assert _git(depot, "rev-list", "--count", "origin/gh-pages..HEAD").stdout.strip() == "1"
