"""Publication des pages HTML sur la branche ``gh-pages`` du dépôt programme.

GitHub Pages sert le dépôt public ``itsanewborn-GIT/SecDailyBrief`` depuis sa branche
``gh-pages`` : ``https://itsanewborn-git.github.io/SecDailyBrief/social/YYYY-MM-DD.html``.
Cette branche ne contient que les pages (``social/``, un ``.nojekyll``) ; elle ne touche
jamais ``main`` ni les commits locaux non publiés du programme.

Le dépôt de travail local est un clone léger de cette seule branche
(``SECD_SOCIAL_PAGES``, défaut ``D:\\Security Code GitHub\\SecDailyBrief-pages``).
``publier_page`` y copie la page du jour et l'index, commit, puis pousse
``HEAD:gh-pages``. ``git`` utilise le gestionnaire d'identifiants déjà en place ;
aucun jeton n'est manipulé ici.
"""

from __future__ import annotations

import os
import shutil
# Appels Git internes; shell=False et variables SECD_SOCIAL_* exclues de l'environnement.
import subprocess  # nosec B404
from pathlib import Path

from . import lecture, page
from .stockage import ecrire_atomique

RACINE_PAGES_DEFAUT = r"D:\Security Code GitHub\SecDailyBrief-pages"
NOM_BRANCHE = "gh-pages"


class ErreurPages(RuntimeError):
    """La page n'a pas pu être publiée sur GitHub Pages."""


def _environnement_git() -> dict[str, str]:
    """Environnement de Git sans les secrets de publication du social.

    Git et ses hooks n'ont besoin ni des identifiants Bluesky/X ni des réglages propres
    au social. On conserve le reste de l'environnement pour le gestionnaire
    d'identifiants Git et le système.
    """
    return {
        variable: valeur
        for variable, valeur in os.environ.items()
        if not variable.upper().startswith("SECD_SOCIAL_")
    }


def _git(depot: Path, *arguments: str, timeout: int = 120) -> subprocess.CompletedProcess:
    try:
        # Arguments internes a Git; shell=False et environnement sans secrets sociaux.
        return subprocess.run(  # nosec B603 B607
            ["git", "-C", str(depot), *arguments],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=_environnement_git(),
            shell=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ErreurPages(f"git {arguments[0] if arguments else ''} : {exc}") from exc


def _resume(processus: subprocess.CompletedProcess) -> str:
    """Fin de la sortie d'erreur, bornée (aucun secret ne transite par git ici)."""
    texte = (processus.stderr or processus.stdout or "").strip()
    return texte[-300:]


def dates_sociales(
    dossier: str | Path, racine_pages: str | Path | None
) -> list[str]:
    """Dates des pages locales et déjà publiées, pour ne jamais rétrécir l'index.

    Les noms qui ne sont pas de vraies dates ``AAAA-MM-JJ`` sont ignorés : un fichier
    égaré dans ``social/`` ne doit pas faire échouer la génération de l'index. Un clone
    absent ou illisible n'empêche pas d'écrire les dates locales.
    """
    dates: set[str] = set()
    sources = [Path(dossier)]
    if racine_pages:
        sources.append(Path(racine_pages) / "social")
    for source in sources:
        try:
            for p in source.glob("????-??-??.html"):
                try:
                    dates.add(lecture.valider_date(p.stem))
                except lecture.JourneeIllisible:
                    continue
        except OSError:
            pass
    return sorted(dates)


def _a_des_commits_a_pousser(depot: Path) -> bool:
    """Vrai si la branche locale contient des commits absents de la référence distante."""
    compteur = _git(
        depot, "rev-list", "--count", f"refs/remotes/origin/{NOM_BRANCHE}..HEAD"
    )
    if compteur.returncode != 0:
        raise ErreurPages(f"git rev-list : {_resume(compteur)}")
    return compteur.stdout.strip() != "0"


def _synchroniser(depot: Path) -> bool:
    """Récupère ``gh-pages`` et avance le clone s'il n'est que derrière.

    Rend vrai après un fast-forward, afin que l'index soit recalculé avec les pages
    distantes que le clone vient de recevoir. Une branche locale en avance ou divergente
    n'est pas modifiée : la publication tentera le push ou signalera l'erreur.
    """
    fetch = _git(depot, "fetch", "-q", "origin", NOM_BRANCHE)
    if fetch.returncode != 0:
        raise ErreurPages(f"git fetch gh-pages : {_resume(fetch)}")
    tete = _git(depot, "rev-parse", "--verify", "HEAD")
    if tete.returncode != 0:
        raise ErreurPages(f"git rev-parse HEAD : {_resume(tete)}")
    distante = _git(depot, "rev-parse", "--verify", f"refs/remotes/origin/{NOM_BRANCHE}")
    if distante.returncode != 0:
        raise ErreurPages(f"git rev-parse origin/{NOM_BRANCHE} : {_resume(distante)}")
    if tete.stdout.strip() == distante.stdout.strip():
        return False
    en_avance = _git(
        depot, "rev-list", "--count", f"refs/remotes/origin/{NOM_BRANCHE}..HEAD"
    )
    if en_avance.returncode != 0:
        raise ErreurPages(f"git rev-list : {_resume(en_avance)}")
    if en_avance.stdout.strip() != "0":
        return False
    ff = _git(depot, "merge", "--ff-only", "-q", f"refs/remotes/origin/{NOM_BRANCHE}")
    if ff.returncode != 0:
        raise ErreurPages(f"git merge --ff-only gh-pages : {_resume(ff)}")
    return True


def publier_page(
    dossier_site: str | Path,
    jour: str,
    depot_pages: str | Path = RACINE_PAGES_DEFAUT,
    *,
    pousser: bool = True,
    timeout: int = 120,
) -> str:
    """Copie la page du jour et l'index dans le clone gh-pages, commit et pousse.

    Le clone est synchronisé par ``fetch`` avant la copie ; s'il n'est que derrière, il
    est avancé par fast-forward et l'index est recalculé avec les pages distantes. Un
    commit local resté après un échec de push est repoussé au passage suivant ; une
    divergence distante lève une erreur explicite au lieu de rendre « rien de neuf ».

    Rend ``"publiée"``, ``"rien de neuf"`` ou ``"locale (non poussée)"`` ; lève
    :class:`ErreurPages` avec un message court sinon.
    """
    site = Path(dossier_site) / "social"
    depot = Path(depot_pages)
    source = site / f"{jour}.html"
    if not source.is_file():
        raise ErreurPages(f"page absente : {source}")
    if not (depot / ".git").exists():
        raise ErreurPages(f"clone gh-pages introuvable : {depot}")
    branche = _git(depot, "rev-parse", "--abbrev-ref", "HEAD")
    if branche.returncode != 0 or branche.stdout.strip() != NOM_BRANCHE:
        raise ErreurPages(
            f"le clone {depot} n'est pas sur {NOM_BRANCHE} "
            f"({branche.stdout.strip() or _resume(branche)})"
        )
    a_avance = False
    if pousser:
        a_avance = _synchroniser(depot)
    dest = depot / "social"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, dest / source.name)
    index = site / "index.html"
    if index.is_file():
        shutil.copyfile(index, dest / "index.html")
    if a_avance:
        ecrire_atomique(
            dest / "index.html",
            page.produire_index(dates_sociales(site, depot)),
        )
    nojekyll = depot / ".nojekyll"
    if not nojekyll.exists():
        nojekyll.write_text("", encoding="utf-8")

    ajout = _git(depot, "add", "--", "social", ".nojekyll")
    if ajout.returncode != 0:
        raise ErreurPages(f"git add : {_resume(ajout)}")
    etat = _git(depot, "diff", "--cached", "--quiet")
    if etat.returncode not in (0, 1):
        raise ErreurPages(f"git diff : {_resume(etat)}")
    a_commite = etat.returncode == 1
    if a_commite:
        commit = _git(depot, "commit", "-q", "-m", f"Page sociale du {jour}")
        if commit.returncode != 0:
            raise ErreurPages(f"git commit : {_resume(commit)}")
    if not pousser:
        return "locale (non poussée)" if a_commite else "rien de neuf"
    if not a_commite and not _a_des_commits_a_pousser(depot):
        return "rien de neuf"
    pousse = _git(depot, "push", "-q", "origin", f"HEAD:{NOM_BRANCHE}", timeout=timeout)
    if pousse.returncode != 0:
        raise ErreurPages(f"git push gh-pages : {_resume(pousse)}")
    return "publiée"
