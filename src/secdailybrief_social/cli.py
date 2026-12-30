"""Interface en ligne de commande : ``apercu``, ``build``, ``pages``, ``publier``,
``alertes``, ``quotidien``.

Exemples (PowerShell, depuis la racine du dépôt) ::

    python -m secdailybrief_social --date 2026-12-19 apercu
    python -m secdailybrief_social --date 2026-12-19 build
    python -m secdailybrief_social --date 2026-12-19 pages --sans-page
    python -m secdailybrief_social --date 2026-12-19 publier --reseau bluesky --dry-run
    python -m secdailybrief_social alertes --dry-run
    python -m secdailybrief_social quotidien --dry-run

Les textes publiés sont en anglais ; les messages de la commande restent en français.

Les secrets viennent uniquement de l'environnement :

- ``SECD_SOCIAL_BLUESKY_IDENTIFIER`` (pseudo ou DID) et
  ``SECD_SOCIAL_BLUESKY_APP_PASSWORD`` (mot de passe d'application dédié) ;
- ``SECD_SOCIAL_X_TOKEN`` (jeton OAuth 2.0 utilisateur, portée ``tweet.write``) ;
- ``SECD_SOCIAL_DISCORD_WEBHOOK`` (URL officielle du webhook du canal Discord) ;
- ``SECD_SOCIAL_TELEGRAM_TOKEN`` et ``SECD_SOCIAL_TELEGRAM_CHAT`` (jeton de bot et
  identifiant de conversation).

Aucun secret n'est accepté sur la ligne de commande, ni écrit dans l'état, ni affiché.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date as _date
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import (
    __version__,
    alertes,
    bluesky,
    discord_api,
    lecture,
    page,
    pages,
    redaction,
    telegram,
    x_api,
)
from . import etat as etat_mod
from .erreurs import IssueIncertaine, RefusDefinitif
from .modele import Composition, Journee
from .stockage import ecrire_atomique
from .verrou import VerrouIndisponible, verrou

RACINE = Path(__file__).resolve().parents[2]
REPONSES_RESEAU = ("bluesky", "x", "discord", "telegram")


def date_par_defaut() -> str:
    """Date du jour à Bruxelles (le rapport du matin est daté là), sinon date locale."""
    try:
        return datetime.now(ZoneInfo("Europe/Brussels")).date().isoformat()
    except (ZoneInfoNotFoundError, OSError):
        return _date.today().isoformat()


def _parseur() -> argparse.ArgumentParser:
    parseur = argparse.ArgumentParser(
        prog="secdailybrief-social",
        description=(
            "Post quotidien des failles prioritaires (X, Bluesky, Discord, Telegram) "
            "et page HTML du jour."
        ),
    )
    parseur.add_argument("--version", action="version", version=__version__)
    parseur.add_argument(
        "--donnees",
        default=os.environ.get("SECD_SOCIAL_DATA", r"D:\SecDailyBrief-data"),
        help="dossier des données SecDailyBrief (archive, stats.db, ssvc_cache.json, alertes)",
    )
    parseur.add_argument("--date", default=None, help="YYYY-MM-DD (défaut : aujourd'hui)")
    parseur.add_argument(
        "--etat",
        default=os.environ.get(
            "SECD_SOCIAL_ETAT", str(RACINE / "state" / "publications.json")
        ),
        help="fichier d'état d'idempotence",
    )
    parseur.add_argument(
        "--sortie",
        default=os.environ.get("SECD_SOCIAL_SORTIE", str(RACINE / "site")),
        help="dossier de sortie du HTML et des textes",
    )
    parseur.add_argument(
        "--pages",
        default=os.environ.get("SECD_SOCIAL_PAGES", pages.RACINE_PAGES_DEFAUT),
        help="clone local de la branche gh-pages du dépôt programme",
    )
    sous = parseur.add_subparsers(dest="commande", required=True)
    sous.add_parser("apercu", help="affiche les deux textes et leur mesure, sans rien écrire")
    sous.add_parser("build", help="écrit la page HTML, les textes et l'index dans --sortie")
    pages_parser = sous.add_parser(
        "pages", help="met à jour la page HTML du jour et l'index, sans publier de posts"
    )
    pages_parser.add_argument(
        "--sans-page",
        action="store_true",
        help="écrit la page et l'index sans les pousser sur GitHub Pages",
    )
    publier = sous.add_parser("publier", help="publie sur un réseau (ou simule avec --dry-run)")
    publier.add_argument("--reseau", choices=list(REPONSES_RESEAU), required=True)
    publier.add_argument(
        "--dry-run",
        action="store_true",
        help="montre ce qui serait publié, sans réseau ni écriture d'état",
    )
    alertes_parser = sous.add_parser(
        "alertes", help="publie les alertes nouvelles depuis le dernier passage (horaire)"
    )
    alertes_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="montre ce qui serait publié, sans réseau ni écriture d'état",
    )
    alertes_parser.add_argument(
        "--sans-page",
        action="store_true",
        help="ne pousse pas la page mise à jour sur GitHub Pages",
    )
    quotidien = sous.add_parser(
        "quotidien", help="construit le rapport du jour, pousse la page et publie les posts"
    )
    quotidien.add_argument(
        "--dry-run",
        action="store_true",
        help="construit et montre, sans réseau ni écriture d'état",
    )
    quotidien.add_argument(
        "--sans-page",
        action="store_true",
        help="ne pousse pas la page sur GitHub Pages",
    )
    return parseur


def _compositions(journee: Journee) -> dict[str, Composition]:
    """Les textes du jour : ceux du moteur (source unique), sinon le calcul historique."""
    url = redaction.url_page(journee.date)
    if journee.textes:
        resultat: dict[str, Composition] = {}
        for reseau in ("x", "bluesky"):
            brut = journee.textes.get(reseau)
            if not isinstance(brut, dict):
                break
            mesure, limite = redaction.mesure_limite(reseau)
            texte = brut.get("texte")
            poids = brut.get("poids")
            limite_declaree = brut.get("limite")
            nb_elements = brut.get("nb_elements")
            avec_cvss = brut.get("avec_cvss")
            variante = brut.get("variante")
            if (
                not isinstance(texte, str)
                or not texte.strip()
                or type(poids) is not int
                or not 0 <= poids <= limite
                or type(limite_declaree) is not int
                or not 0 < limite_declaree <= limite
                or type(nb_elements) is not int
                or not 0 <= nb_elements <= len(journee.retenus)
                or type(avec_cvss) is not bool
                or not isinstance(variante, str)
                or not variante.strip()
            ):
                break
            try:
                texte.encode("utf-8")
                variante.encode("utf-8")
            except UnicodeEncodeError:
                break
            poids_reel = mesure(texte)
            if poids_reel > limite:
                break
            resultat[reseau] = Composition(
                texte=texte,
                poids=poids_reel,
                limite=limite,
                nb_elements=nb_elements,
                avec_cvss=avec_cvss,
                variante=variante,
            )
        else:
            resultat["discord"] = redaction.texte_discord(journee, url)
            resultat["telegram"] = redaction.texte_telegram(journee, url)
            return resultat
    return {
        "x": redaction.texte_x(journee, url),
        "bluesky": redaction.texte_bluesky(journee, url),
        "discord": redaction.texte_discord(journee, url),
        "telegram": redaction.texte_telegram(journee, url),
    }


def _unite(reseau: str) -> str:
    if reseau == "x":
        return "pondérés"
    if reseau in ("discord", "telegram"):
        return "unités UTF-16"
    return "caractères"


def _apercu(journee: Journee) -> int:
    for reseau in REPONSES_RESEAU:
        composition = _compositions(journee)[reseau]
        print(
            f"--- {reseau} : {composition.poids}/{composition.limite} {_unite(reseau)} "
            f"— variante : {composition.variante} ---"
        )
        print(composition.texte)
    return 0


def _resume(journee: Journee, compositions: dict[str, Composition]) -> dict:
    return {
        "date": journee.date,
        "compteurs": {
            "total": journee.total,
            "critiques": journee.critiques,
            "importants": journee.importants,
            "cves": journee.cves,
        },
        "retenus": [
            {
                "nom": c.nom,
                "titre": c.titre,
                "cvss": c.cvss,
                "epss": c.epss,
                "sources": c.sources,
                "exploitation_active": c.exploitation_active,
                "automatable": c.automatable,
                "kev": c.kev,
                "ransomware": c.ransomware,
                "cves": list(c.cves),
                "lien": c.lien,
                "ttps": list(c.ttps),
            }
            for c in journee.retenus
        ],
        "textes": {
            reseau: {
                "texte": composition.texte,
                "poids": composition.poids,
                "limite": composition.limite,
                "nb_elements": composition.nb_elements,
                "avec_cvss": composition.avec_cvss,
                "variante": composition.variante,
            }
            for reseau, composition in compositions.items()
        },
    }


def _build(args, journee: Journee) -> int:
    compositions = _compositions(journee)
    dossier = Path(args.sortie) / "social"
    url = redaction.url_page(journee.date)
    # Le rapport complet (celui du mail) est déroulé sous la page compacte, même URL.
    rapport_html = None
    try:
        rapport_html = page.corps_du_rapport(
            (Path(args.donnees) / "archive" / f"{journee.date}.html").read_text(encoding="utf-8")
        )
    except OSError:
        rapport_html = None
    if rapport_html:
        rapport_html = page.corriger_titres_du_rapport(rapport_html, journee)
    ecrire_atomique(
        dossier / f"{journee.date}.html",
        page.produire_page(
            journee, url, rapport_html,
            alertes.lire_publiees(args.donnees, journee.date),
        ),
    )
    for reseau, composition in compositions.items():
        ecrire_atomique(dossier / f"{journee.date}.{reseau}.txt", composition.texte + "\n")
    ecrire_atomique(
        dossier / f"{journee.date}.json",
        json.dumps(_resume(journee, compositions), ensure_ascii=False, indent=1) + "\n",
    )
    dates = _dates_sociales(dossier, getattr(args, "pages", None))
    ecrire_atomique(dossier / "index.html", page.produire_index(dates))
    print(f"Page écrite : {dossier / (journee.date + '.html')}")
    print(f"Page publique attendue : {url}")
    textes = ", ".join(
        f"{journee.date}.{reseau}.txt ({composition.poids} {_unite(reseau)})"
        for reseau, composition in compositions.items()
    )
    print(f"Textes : {textes}")
    return 0


def _identifiants_bluesky() -> tuple[str, str] | None:
    identifiant = os.environ.get("SECD_SOCIAL_BLUESKY_IDENTIFIER", "").strip()
    # Un handle est parfois collé avec son « @ » (affiché par l'application) : le
    # createSession veut le handle ou le DID, sans arobase.
    identifiant = identifiant.lstrip("@").strip()
    mot_de_passe = os.environ.get("SECD_SOCIAL_BLUESKY_APP_PASSWORD", "")
    if identifiant and mot_de_passe:
        return identifiant, mot_de_passe
    return None


def _jeton_x() -> str:
    return os.environ.get("SECD_SOCIAL_X_TOKEN", "").strip()


def _webhook_discord() -> str:
    return os.environ.get("SECD_SOCIAL_DISCORD_WEBHOOK", "").strip()


def _identifiants_telegram() -> tuple[str, str] | None:
    jeton = os.environ.get("SECD_SOCIAL_TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("SECD_SOCIAL_TELEGRAM_CHAT", "").strip()
    if jeton and chat:
        return jeton, chat
    return None


def _telegram_manquant() -> str | None:
    """Variable Telegram absente lorsque l'autre est renseignée, sinon ``None``."""
    jeton = os.environ.get("SECD_SOCIAL_TELEGRAM_TOKEN", "").strip()
    chat = os.environ.get("SECD_SOCIAL_TELEGRAM_CHAT", "").strip()
    if bool(jeton) == bool(chat):
        return None
    return "SECD_SOCIAL_TELEGRAM_CHAT" if jeton else "SECD_SOCIAL_TELEGRAM_TOKEN"


def _reseaux_configures() -> list[str]:
    """Réseaux dont les variables d'environnement sont présentes (ordre stable)."""
    reseaux: list[str] = []
    if _identifiants_bluesky() is not None:
        reseaux.append("bluesky")
    if _jeton_x():
        reseaux.append("x")
    if _webhook_discord():
        reseaux.append("discord")
    if _identifiants_telegram() is not None:
        reseaux.append("telegram")
    return reseaux


def _executer_publication(
    etat: dict,
    chemin_etat: Path,
    cle_jour: str,
    reseau: str,
    composition: Composition,
    *,
    cles_lot: tuple[str, ...] | None = None,
) -> str:
    """Publie un texte pour (``cle_jour``, ``reseau``) selon l'état.

    Rend ``publie``, ``deja_publie``, ``refuse``, ``echec`` ou ``incertain``.
    Les identifiants sont lus dans l'environnement (l'appelant a vérifié leur présence).
    Pour un lot d'alertes (``cles_lot``), l'ordre des clés et le texte exact sont mémorisés
    avant l'appel réseau ; après succès, toutes les clés sont notées ``publie`` dans une
    seule écriture d'état.
    """
    est_lot_alerte = cles_lot is not None
    if est_lot_alerte:
        lot = tuple(dict.fromkeys((cle_jour, *cles_lot)))
        autres_cles = tuple(cle for cle in lot if cle != cle_jour)
    else:
        lot = (cle_jour,)
        autres_cles = ()
    texte = composition.texte
    mesure, limite = redaction.mesure_limite(reseau)
    try:
        texte.encode("utf-8")
        composition.variante.encode("utf-8")
    except UnicodeEncodeError:
        print(
            f"{reseau} : publication refusée — texte ou variante non encodable en UTF-8.",
            file=sys.stderr,
        )
        return "refuse"
    decision = etat_mod.decider(
        etat,
        cle_jour,
        reseau,
        texte,
        reprise_idempotente=(reseau == "bluesky"),
    )
    if decision.action == "deja_publie":
        print(f"{reseau} : {decision.raison} — rien n'est renvoyé.")
        return "deja_publie"
    if decision.action == "refuser":
        print(f"{reseau} : publication refusée — {decision.raison}", file=sys.stderr)
        return "refuse"
    if mesure(texte) > limite:
        print(
            f"{reseau} : publication refusée — texte au-delà de la limite de {limite}.",
            file=sys.stderr,
        )
        return "refuse"

    # Le journal note l'intention AVANT l'appel réseau : une panne au milieu laisse
    # une trace « en_cours », jamais un silence qui autoriserait un second envoi.
    intention = {
        "statut": "en_cours",
        "empreinte": etat_mod.empreinte(texte),
        "variante": composition.variante,
    }
    if est_lot_alerte:
        intention["cles_lot"] = list(lot)
        intention["texte_lot"] = texte
    etat_mod.noter(etat, cle_jour, reseau, **intention)
    etat_mod.enregistrer(chemin_etat, etat)
    try:
        if reseau == "bluesky":
            identifiants = _identifiants_bluesky()
            if identifiants is None:
                raise RuntimeError("Identifiants Bluesky absents pendant la publication.")
            publication = bluesky.publier(
                identifiant=identifiants[0],
                mot_de_passe_app=identifiants[1],
                texte=texte,
                jour=cle_jour,
            )
            champs = {
                "statut": "publie",
                "uri": publication.uri,
                "cid": publication.cid,
                "deja_presente": publication.deja_presente,
                "erreur": "",
            }
        elif reseau == "x":
            publication_x = x_api.publier(jeton=_jeton_x(), texte=texte)
            champs = {"statut": "publie", "id": publication_x.id, "erreur": ""}
        elif reseau == "discord":
            webhook = _webhook_discord()
            if not webhook:
                raise RuntimeError("Webhook Discord absent pendant la publication.")
            publication_discord = discord_api.publier(webhook=webhook, texte=texte)
            champs = {
                "statut": "publie",
                "id": publication_discord.id,
                "erreur": "",
            }
        elif reseau == "telegram":
            identifiants = _identifiants_telegram()
            if identifiants is None:
                raise RuntimeError("Identifiants Telegram absents pendant la publication.")
            publication_telegram = telegram.publier(
                jeton=identifiants[0], chat=identifiants[1], texte=texte
            )
            champs = {
                "statut": "publie",
                "id": str(publication_telegram.message_id),
                "erreur": "",
            }
        else:
            raise ValueError(f"réseau inconnu : {reseau!r}")
    except RefusDefinitif as exc:
        for cle in lot:
            etat_mod.noter(etat, cle, reseau, statut="echec", erreur=str(exc)[:200])
        entree = etat["journees"][cle_jour][reseau]
        entree.pop("cles_lot", None)
        entree.pop("texte_lot", None)
        etat_mod.enregistrer(chemin_etat, etat)
        print(f"{reseau} : refus définitif — {exc}", file=sys.stderr)
        return "echec"
    except IssueIncertaine as exc:
        for cle in lot:
            etat_mod.noter(etat, cle, reseau, statut="incertain", erreur=str(exc)[:200])
        etat_mod.enregistrer(chemin_etat, etat)
        print(
            f"{reseau} : issue incertaine — {exc}. État « incertain » enregistré : "
            "vérifiez sur le réseau avant toute reprise.",
            file=sys.stderr,
        )
        return "incertain"
    except Exception as exc:  # noqa: BLE001 - frontière : on ne sait pas, donc incertain
        for cle in lot:
            etat_mod.noter(
                etat, cle, reseau, statut="incertain", erreur=type(exc).__name__
            )
        etat_mod.enregistrer(chemin_etat, etat)
        print(
            f"{reseau} : erreur inattendue ({type(exc).__name__}) — état « incertain ». "
            "Vérifiez sur le réseau avant toute reprise.",
            file=sys.stderr,
        )
        return "incertain"
    etat_mod.noter(etat, cle_jour, reseau, **champs)
    modele = etat["journees"][cle_jour][reseau]
    champs_lot = {
        k: v for k, v in modele.items() if k not in ("maj", "cles_lot", "texte_lot")
    }
    for autre in autres_cles:
        etat_mod.noter(etat, autre, reseau, **champs_lot)
    if est_lot_alerte:
        entree = etat["journees"][cle_jour][reseau]
        entree.pop("cles_lot", None)
        entree.pop("texte_lot", None)
    etat_mod.enregistrer(chemin_etat, etat)
    if reseau == "bluesky":
        print(f"Bluesky : publié — {champs.get('uri')} ({champs.get('cid')})")
    elif reseau == "x":
        print(f"X : publié — tweet {champs.get('id')}")
    elif reseau == "discord":
        print(f"Discord : publié — message {champs.get('id') or '(sans identifiant)'}")
    else:
        print(f"Telegram : publié — message {champs.get('id')}")
    return "publie"


def _lot_alerte_en_suspens(
    etat: dict, jour: str, reseau: str
) -> tuple[str, tuple[str, ...], str, str] | None:
    """Lot d'alertes non résolu mémorisé pour (jour, réseau), s'il existe."""
    journees = etat.get("journees")
    if not isinstance(journees, dict):
        return None
    prefixe = f"alerte-{jour}-"
    for cle, reseaux in journees.items():
        if not (isinstance(cle, str) and cle.startswith(prefixe)):
            continue
        if not isinstance(reseaux, dict):
            continue
        entree = reseaux.get(reseau)
        if not isinstance(entree, dict) or entree.get("statut") not in (
            "en_cours",
            "incertain",
        ):
            continue
        cles = entree.get("cles_lot")
        texte = entree.get("texte_lot")
        variante = entree.get("variante")
        if not (isinstance(cles, list) and cles and all(isinstance(c, str) for c in cles)):
            continue
        if not all(c.startswith(prefixe) for c in cles):
            continue
        if cles[0] != cle or not isinstance(texte, str) or not isinstance(variante, str):
            continue
        return cle, tuple(cles), texte, variante
    return None


def _publier_sous_verrou(args, journee: Journee, composition: Composition, chemin_etat: Path) -> int:
    reseau = args.reseau
    try:
        etat = etat_mod.charger(chemin_etat)
    except etat_mod.EtatIllisible as exc:
        print(f"Publication refusée : {exc}", file=sys.stderr)
        return 2
    decision = etat_mod.decider(
        etat,
        journee.date,
        reseau,
        composition.texte,
        reprise_idempotente=(reseau == "bluesky"),
    )
    if args.dry_run:
        print(
            f"[dry-run] {reseau} : {composition.poids}/{composition.limite} "
            f"{_unite(reseau)} — variante : {composition.variante}"
        )
        print(composition.texte)
        print(f"[dry-run] décision : {decision.action} — {decision.raison}")
        return 0
    if decision.action == "deja_publie":
        print(f"{reseau} : {decision.raison} — rien n'est renvoyé.")
        return 0
    if decision.action == "refuser":
        print(f"{reseau} : publication refusée — {decision.raison}", file=sys.stderr)
        return 2

    if reseau == "bluesky" and _identifiants_bluesky() is None:
        print(
            "Bluesky : variables SECD_SOCIAL_BLUESKY_IDENTIFIER et "
            "SECD_SOCIAL_BLUESKY_APP_PASSWORD manquantes ; utilisez --dry-run "
            "pour un aperçu sans réseau.",
            file=sys.stderr,
        )
        return 2
    if reseau == "x" and not _jeton_x():
        print(
            "X : variable SECD_SOCIAL_X_TOKEN manquante ; utilisez --dry-run pour "
            "un aperçu ou publiez le texte manuellement.",
            file=sys.stderr,
        )
        return 2
    if reseau == "discord" and not _webhook_discord():
        print(
            "Discord : variable SECD_SOCIAL_DISCORD_WEBHOOK manquante ; utilisez "
            "--dry-run pour un aperçu sans réseau.",
            file=sys.stderr,
        )
        return 2
    if reseau == "telegram":
        manquant = _telegram_manquant()
        if manquant:
            print(
                f"Telegram : variable {manquant} manquante ; utilisez --dry-run pour "
                "un aperçu sans réseau.",
                file=sys.stderr,
            )
            return 2
        if _identifiants_telegram() is None:
            print(
                "Telegram : variables SECD_SOCIAL_TELEGRAM_TOKEN et "
                "SECD_SOCIAL_TELEGRAM_CHAT manquantes ; utilisez --dry-run pour un aperçu "
                "sans réseau.",
                file=sys.stderr,
            )
            return 2

    issue = _executer_publication(etat, chemin_etat, journee.date, reseau, composition)
    return 0 if issue in ("publie", "deja_publie") else 1


def _publier(args, journee: Journee) -> int:
    composition = _compositions(journee)[args.reseau]
    chemin_etat = Path(args.etat)
    if args.dry_run:
        # Aucune écriture (ni état, ni verrou, ni dossier) : une simulation est une lecture.
        return _publier_sous_verrou(args, journee, composition, chemin_etat)
    chemin_verrou = chemin_etat.with_name(chemin_etat.name + ".lock")
    try:
        with verrou(chemin_verrou):
            return _publier_sous_verrou(args, journee, composition, chemin_etat)
    except VerrouIndisponible as exc:
        print(f"Une autre publication tient le verrou ({exc}) ; rien n'est fait.", file=sys.stderr)
        return 2


def _rafraichir_page_alertes(args, jour: str) -> bool:
    """Réécrit la page du jour avec les alertes livrées, puis la pousse sur GitHub Pages.

    Avant le passage quotidien, la page contient les alertes et annonce le rapport plus bas ;
    dès qu'il existe, le même fichier porte en tête les alertes immédiates et dessous le
    rapport complet. Si le rapport devient illisible, une page complète déjà présente
    est conservée telle quelle. Sans alerte ni page ni rapport, aucune page n'est créée.
    """
    dossier = Path(args.sortie) / "social"
    alertes_jour = alertes.lire_publiees(args.donnees, jour)
    try:
        journee = lecture.charger_journee(args.donnees, jour)
    except lecture.JourneeIllisible:
        journee = None
    cible = dossier / f"{jour}.html"
    if journee is None:
        if cible.is_file():
            try:
                existant = cible.read_text(encoding="utf-8")
            except OSError:
                existant = None
            if existant is not None and page.MARQUEUR_PAGE_ALERTES not in existant:
                print(f"Rapport du {jour} illisible : page complète existante conservée.")
                return True
        if not alertes_jour and not cible.exists():
            print(f"Ni alerte ni rapport publié pour le {jour} : page non créée.")
            return True
        contenu = page.produire_page_alertes(jour, alertes_jour)
    else:
        rapport_html = None
        try:
            rapport_html = page.corps_du_rapport(
                (Path(args.donnees) / "archive" / f"{jour}.html").read_text(encoding="utf-8")
            )
        except OSError:
            rapport_html = None
        if rapport_html:
            rapport_html = page.corriger_titres_du_rapport(rapport_html, journee)
        contenu = page.produire_page(
            journee, redaction.url_page(jour), rapport_html, alertes=alertes_jour
        )
    dossier.mkdir(parents=True, exist_ok=True)
    ecrire_atomique(cible, contenu)
    dates = _dates_sociales(dossier, getattr(args, "pages", None))
    ecrire_atomique(dossier / "index.html", page.produire_index(dates))
    if getattr(args, "sans_page", False):
        print(f"Page écrite (non poussée) : {cible}")
        return True
    try:
        resultat = pages.publier_page(args.sortie, jour, args.pages)
    except pages.ErreurPages as exc:
        print(f"Page non publiée : {exc}", file=sys.stderr)
        return False
    print(f"Page GitHub Pages : {resultat}")
    return True


def _dates_sociales(dossier: Path, racine_pages: str | Path | None) -> list[str]:
    """Dates des pages locales et déjà publiées, pour ne jamais rétrécir l'index.

    Le dossier local peut être antérieur à la branche ``gh-pages`` (ou avoir été recréé
    partiellement). L'index publié doit garder toutes les pages présentes des deux côtés.
    Un clone absent ou illisible n'empêche pas d'écrire les dates locales. Les noms qui
    ne sont pas de vraies dates ``AAAA-MM-JJ`` sont ignorés : un fichier égaré dans
    ``social/`` ne doit pas faire échouer la génération de l'index.
    """
    dates: set[str] = set()
    sources = [dossier]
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


def _pages(args) -> int:
    """Régénère la page du jour et l'index, sans posts ni écriture de l'état social."""
    jour = args.date or date_par_defaut()
    try:
        jour = lecture.valider_date(jour)
    except lecture.JourneeIllisible as exc:
        print(f"Date invalide : {exc}", file=sys.stderr)
        return 2
    return 0 if _rafraichir_page_alertes(args, jour) else 1


def _alertes_sous_verrou(args, chemin_etat: Path) -> int:
    dossier = Path(args.donnees)
    try:
        etat = etat_mod.charger(chemin_etat)
    except etat_mod.EtatIllisible as exc:
        print(f"Alertes refusées : {exc}", file=sys.stderr)
        return 2
    jour = args.date or date_par_defaut()
    try:
        jour = lecture.valider_date(jour)
    except lecture.JourneeIllisible as exc:
        print(f"Date invalide : {exc}", file=sys.stderr)
        return 2
    manquant = _telegram_manquant()
    if manquant:
        print(
            f"Alertes refusées : {manquant} manquante pour Telegram ; configuration "
            "partielle, aucune alerte n'est mémorisée.",
            file=sys.stderr,
        )
        return 2
    if not args.dry_run and not _rafraichir_page_alertes(args, jour):
        print("Page non publiée : aucun post ni mémorisation des clés.", file=sys.stderr)
        return 1
    cles = alertes.lire_cles(dossier)
    vues = etat.get("alertes_vues")
    if not isinstance(vues, list):
        # Amorçage : ce qui a été alerté avant ce dépôt n'est pas reposté.
        if args.dry_run:
            print(f"[dry-run] amorçage : {len(cles)} clé(s) d'alerte seraient mémorisées")
            return 0
        etat["alertes_vues"] = list(cles)
        etat_mod.enregistrer(chemin_etat, etat)
        print(f"Amorçage : {len(cles)} clé(s) d'alerte mémorisées, aucun post.")
        return 0
    connues = {str(x) for x in vues}
    nouvelles = [k for k in cles if k not in connues]
    if not nouvelles:
        print("Aucune nouvelle alerte.")
        return 0

    items = alertes.construire_alertes(nouvelles, alertes.lire_majors(dossier))
    if not items:
        if not args.dry_run:
            etat["alertes_vues"] = list(cles)
            etat_mod.enregistrer(chemin_etat, etat)
        print("Nouvelle(s) clé(s) sans alerte publiable, mémorisées.")
        return 0
    url = alertes.lien_lot(jour, items)
    reseaux = _reseaux_configures()

    if args.dry_run:
        for reseau in reseaux or []:
            composition = alertes.composer_lot(items, url, reseau)
            print(
                f"[dry-run] lot de {len(items)} alerte(s) → {reseau} : "
                f"{composition.poids}/{composition.limite} {_unite(reseau)} "
                f"— {composition.variante}"
            )
            print(composition.texte)
        if not reseaux:
            print(
                f"[dry-run] {len(items)} alerte(s) à publier, mais aucun réseau configuré."
            )
        print(f"[dry-run] {len(nouvelles)} clé(s) seraient mémorisées.")
        return 0

    if not reseaux:
        etat["alertes_vues"] = list(cles)
        etat_mod.enregistrer(chemin_etat, etat)
        print("Aucun réseau configuré : alertes ignorées et clés mémorisées.")
        return 0

    echecs = 0
    for reseau in reseaux:
        while True:
            suspendu = _lot_alerte_en_suspens(etat, jour, reseau)
            if suspendu is not None:
                cle_etat, cles_lot, texte_lot, variante = suspendu
                mesure, limite = redaction.mesure_limite(reseau)
                composition = Composition(
                    texte=texte_lot,
                    poids=mesure(texte_lot),
                    limite=limite,
                    nb_elements=len(cles_lot),
                    avec_cvss=False,
                    variante=variante,
                )
            else:
                en_attente = []
                for alerte in items:
                    entree = etat_mod.entree(etat, f"alerte-{jour}-{alerte.cle}", reseau)
                    if not (isinstance(entree, dict) and entree.get("statut") == "publie"):
                        en_attente.append(alerte)
                if not en_attente:
                    break
                url_lot = alertes.lien_lot(jour, en_attente)
                composition = alertes.composer_lot(
                    en_attente, url_lot, reseau, raccourcir=alertes.raccourcir_lien)
                cles_lot = tuple(f"alerte-{jour}-{alerte.cle}" for alerte in en_attente)
                cle_etat = cles_lot[0]
            issue = _executer_publication(
                etat,
                chemin_etat,
                cle_etat,
                reseau,
                composition,
                cles_lot=cles_lot,
            )
            if issue in ("echec", "incertain", "refuse"):
                echecs += 1
                break
            if issue != "publie":
                break
            # Un seul envoi couvre tout le lot. Le texte et l'ordre du lot sont mémorisés
            # avant l'appel réseau : une reprise Bluesky rejoue exactement ce texte sous
            # la même clé, puis les alertes arrivées entre-temps forment un lot séparé.
    if echecs:
        print(
            f"{echecs} publication(s) en échec ou incertaine(s) : clés non mémorisées, "
            "reprise au prochain passage (sans renvoi de ce qui est déjà publié).",
            file=sys.stderr,
        )
        return 1
    etat["alertes_vues"] = list(cles)
    etat_mod.enregistrer(chemin_etat, etat)
    print(f"{len(items)} alerte(s) traitée(s), {len(nouvelles)} clé(s) mémorisées.")
    return 0


def _alertes(args) -> int:
    chemin_etat = Path(args.etat)
    if args.dry_run:
        return _alertes_sous_verrou(args, chemin_etat)
    chemin_verrou = chemin_etat.with_name(chemin_etat.name + ".lock")
    try:
        with verrou(chemin_verrou):
            return _alertes_sous_verrou(args, chemin_etat)
    except VerrouIndisponible as exc:
        print(f"Une autre publication tient le verrou ({exc}) ; rien n'est fait.", file=sys.stderr)
        return 2


def _quotidien(args) -> int:
    manquant = _telegram_manquant()
    if manquant:
        print(
            f"Quotidien refusé : {manquant} manquante pour Telegram ; configuration "
            "partielle, aucune page ni aucun post.",
            file=sys.stderr,
        )
        return 2
    jour = args.date or date_par_defaut()
    try:
        journee = lecture.charger_journee(args.donnees, jour)
    except lecture.JourneeIllisible as exc:
        # Le rapport du jour n'est pas encore écrit : la tâche répète, rien n'échoue.
        print(f"Rapport du {jour} indisponible : {exc}")
        return 0
    _build(args, journee)
    compositions = _compositions(journee)
    if args.dry_run:
        print("[dry-run] quotidien : la page ne serait pas poussée"
              if not args.sans_page else "[dry-run] quotidien : page non poussée (--sans-page)")
        for reseau in _reseaux_configures():
            composition = compositions[reseau]
            print(
                f"[dry-run] publierait {reseau} : {composition.poids}/{composition.limite} "
                f"{_unite(reseau)} — {composition.variante}"
            )
        if not _reseaux_configures():
            print("[dry-run] aucun réseau configuré : aucun post ne serait envoyé.")
        return 0

    if not args.sans_page:
        try:
            compte = pages.publier_page(args.sortie, jour, args.pages)
        except pages.ErreurPages as exc:
            print(f"Page non publiée : {exc}", file=sys.stderr)
            return 1
        print(f"Page GitHub Pages : {compte}")

    reseaux = _reseaux_configures()
    if not reseaux:
        print("Aucun réseau configuré : posts non publiés (variables d'environnement absentes).")
        return 0

    chemin_etat = Path(args.etat)
    chemin_verrou = chemin_etat.with_name(chemin_etat.name + ".lock")
    try:
        with verrou(chemin_verrou):
            try:
                etat = etat_mod.charger(chemin_etat)
            except etat_mod.EtatIllisible as exc:
                print(f"Publication refusée : {exc}", file=sys.stderr)
                return 2
            echecs = 0
            for reseau in reseaux:
                issue = _executer_publication(
                    etat, chemin_etat, jour, reseau, compositions[reseau]
                )
                if issue in ("echec", "incertain", "refuse"):
                    echecs += 1
            return 1 if echecs else 0
    except VerrouIndisponible as exc:
        print(f"Une autre publication tient le verrou ({exc}) ; rien n'est fait.", file=sys.stderr)
        return 2


def main(argv: list[str] | None = None) -> int:
    args = _parseur().parse_args(argv)
    jour = args.date or date_par_defaut()
    if args.commande == "quotidien":
        return _quotidien(args)
    if args.commande == "alertes":
        return _alertes(args)
    if args.commande == "pages":
        return _pages(args)
    try:
        journee = lecture.charger_journee(args.donnees, jour)
    except lecture.JourneeIllisible as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 2
    if args.commande == "apercu":
        return _apercu(journee)
    if args.commande == "build":
        return _build(args, journee)
    if args.commande == "publier":
        return _publier(args, journee)
    return 2  # pragma: no cover - argparse refuse déjà une commande inconnue


__all__ = ["date_par_defaut", "main"]
