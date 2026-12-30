"""Page HTML publique du jour, autonome et sans ressource externe.

La page est **en anglais** (décision de l'utilisateur du 19 décembre 2026). Elle porte
les faits, les sources, la méthode, le lien vers le dépôt du programme et les balises
Open Graph / Twitter. Tout texte venu d'un flux est échappé ; toute URL affichée doit
être en http(s).
"""

from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import quote

import nh3

from . import redaction
from .alertes import AlertePubliee, ancre_alerte
from .modele import Candidat, Journee

DEPOT_PROGRAMME = "https://github.com/itsanewborn-GIT/SecDailyBrief"
NOM_PROGRAMME = "SecDailyBrief"
MARQUEUR_PAGE_ALERTES = '<meta name="secdailybrief-page" content="alerts-only">'
_ANCIEN_MARQUEUR_PAGE_ALERTES = (
    "The full daily report of the day will appear below on this same page"
)
_MARQUEUR_RAPPORT_RISQUES = '<h2 id="risks">Risks to watch</h2>'
_MARQUEUR_RAPPORT_METHODE = "<h2>Method</h2>"
_ORIGINES_LOGOS = (
    "https://itsanewborn-git.github.io/",
    "https://hormerty.github.io/",
)
_NOMS_LOGOS = ("x", "bluesky", "telegram")
# Une seule source de vérité pour la CSP et le filtre d'attributs : les trois logos
# réellement publiés, sur l'origine actuelle et l'ancienne origine du compte.
# Discord n'a plus de logo : le pied du rapport porte un lien texte.
LOGOS_PARTAGE = tuple(
    f"{origine}SecDailyBrief/social/logos/{nom}.png"
    for origine in _ORIGINES_LOGOS
    for nom in _NOMS_LOGOS
)

# La page a un <style> et le rapport du moteur des styles en ligne : la CSP doit les
# autoriser. Les scripts, objets, formulaires et bases d'URL sont interdits ; les seules
# images admises sont les logos de partage servis par le site du programme.
CSP = (
    "default-src 'none'; script-src 'none'; object-src 'none'; "
    "style-src 'unsafe-inline'; "
    f"img-src {' '.join(LOGOS_PARTAGE)}; base-uri 'none'; form-action 'none'"
)
META_CSP = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'

# Le rapport HTML du moteur est une donnée non fiable au point d'insertion. Cette liste
# blanche ne retient que le balisage produit par render_html() dans les rapports réels.
TAGS_RAPPORT = frozenset({
    "a", "b", "br", "div", "h1", "h2", "h3", "img", "li", "ol", "p", "small", "span",
    "strong", "ul",
})
ATTRIBUTS_RAPPORT = {
    "a": frozenset({"href", "target", "title", "style"}),
    "div": frozenset({"id", "role", "style"}),
    "h1": frozenset({"style"}),
    "h2": frozenset({"style"}),
    "h3": frozenset({"style"}),
    "img": frozenset({"src", "alt", "width", "height", "style"}),
    "li": frozenset({"style"}),
    "ol": frozenset({"style"}),
    "p": frozenset({"style"}),
    "small": frozenset({"style"}),
    "span": frozenset({"style"}),
    "ul": frozenset({"style"}),
}
PROPRIETES_STYLE_RAPPORT = frozenset({
    "background-color", "border", "border-bottom", "border-radius", "border-top", "color",
    "font-size", "line-height", "margin", "margin-bottom", "margin-top", "padding", "text-align",
    "text-decoration", "vertical-align", "white-space",
})
_BACKGROUND_HEX = re.compile(
    r"(?i)(^|;)\s*background\s*:\s*(#[0-9a-f]{3,8})\s*(?=;|$)"
)

_MOIS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

_STYLE = """
:root { color-scheme: light; --encre:#1c1e21; --doux:#555c66; --trait:#d7dbe0;
        --fond:#f5f6f8; --carte:#ffffff; --accent:#b3261e; }
* { box-sizing: border-box; }
body { margin:0; background:var(--fond); color:var(--encre);
       font:17px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif; }
main { max-width: 46rem; margin: 0 auto; padding: 2rem 1.1rem 3rem; }
a { color:#0b4f9c; }
header .marque { margin:0; color:var(--doux); font-size:.9rem; letter-spacing:.02em; }
h1 { margin:.3rem 0 .4rem; font-size:1.9rem; line-height:1.2; }
.chiffres { margin:.2rem 0 1.6rem; color:var(--doux); }
h2 { margin:2.2rem 0 .8rem; font-size:1.3rem; border-bottom:2px solid var(--trait); padding-bottom:.25rem; }
ol.risques { list-style:none; margin:0; padding:0; }
ol.risques > li { background:var(--carte); border:1px solid var(--trait);
                  border-left:4px solid var(--accent); border-radius:6px;
                  padding:1rem 1.1rem; margin:0 0 1rem; }
ol.risques h3 { margin:0 0 .35rem; font-size:1.2rem; }
.alertes-immediates { list-style:none; margin:0; padding:0; }
.alertes-immediates > li { background:var(--carte); border:1px solid var(--trait);
                          border-left:4px solid #d98b00; border-radius:6px;
                          padding:.85rem 1rem; margin:0 0 .7rem; }
.alertes-immediates > li.ia { border-left-color:#6f42c1; }
.alertes-immediates h3 { margin:0 0 .3rem; font-size:1.08rem; }
.alerte-meta { margin:.1rem 0; color:var(--doux); font-size:.9rem; }
.faits { margin:0 0 .6rem; font-weight:600; }
.resume-alerte { margin:.25rem 0 .45rem; }
.metriques { margin:.2rem 0 .4rem; padding-left:1.2rem; color:var(--doux); font-size:.93rem; }
.metriques li { margin:.1rem 0; }
.cves, .source { margin:.25rem 0; font-size:.93rem; }
ul.priorites { padding-left:1.2rem; }
ul.priorites li { margin:.55rem 0; }
.pastille { display:inline-block; background:#fdecea; color:var(--accent);
            border-radius:4px; padding:0 .35rem; font-size:.8rem; font-weight:700; }
.note { color:var(--doux); font-size:.92rem; }
footer { margin-top:2.6rem; padding-top:1rem; border-top:1px solid var(--trait);
         color:var(--doux); font-size:.9rem; }
code { font-family: ui-monospace, Consolas, monospace; font-size:.92em; }
""".strip()


def date_en(jour: str) -> str:
    """« 2026-12-19 » → « 19 December 2026 » (sans dépendre de la locale de la machine)."""
    annee, mois, num = jour.split("-")
    return f"{int(num)} {_MOIS[int(mois) - 1]} {annee}"


def _e(texte: object) -> str:
    return html.escape(str(texte), quote=True)


def _filtrer_attribut_rapport(tag: str, attribut: str, valeur: str) -> str | None:
    """Restreint les quelques attributs qui dépassent une simple liste blanche de noms."""
    if attribut == "style":
        # Le moteur écrit encore ``background:#fff7d6``. nh3 filtre les propriétés
        # autorisées, pas leur valeur : on ne garde donc que le raccourci d'une couleur
        # hexadécimale, réécrit en background-color. background:url(...) est supprimé.
        return _BACKGROUND_HEX.sub(r"\1background-color:\2", valeur)
    if tag == "a" and attribut == "target":
        return valeur if valeur == "_blank" else None
    if tag == "div" and attribut == "role":
        return valeur if valeur == "note" else None
    if tag == "img" and attribut == "src":
        return valeur if valeur in LOGOS_PARTAGE else None
    return valeur


def assainir_rapport_html(rapport: str) -> str:
    """Assainit le fragment HTML du moteur avant de l'insérer dans la page publique.

    nh3 (Ammonia) analyse le HTML et le CSS ; une expression régulière n'est jamais la
    frontière de sécurité pour le balisage. Les balises et attributs absents de la liste
    blanche sont retirés par nh3, qui ajoute aussi rel="noopener noreferrer" aux liens.
    """
    return nh3.clean(
        rapport,
        tags=set(TAGS_RAPPORT),
        attributes={tag: set(attrs) for tag, attrs in ATTRIBUTS_RAPPORT.items()},
        clean_content_tags={"embed", "iframe", "math", "noscript", "object", "script", "style",
                            "svg", "template"},
        url_schemes={"http", "https"},
        link_rel="noopener noreferrer",
        filter_style_properties=set(PROPRIETES_STYLE_RAPPORT),
        attribute_filter=_filtrer_attribut_rapport,
    )


def _lien_http(url: str) -> str | None:
    """Ne rend que les URL http(s) ; tout autre schéma est ignoré (échappé en texte sinon)."""
    if isinstance(url, str) and url.lower().startswith(("https://", "http://")):
        return url
    return None


def _a_facettes(url: str, libelle: str) -> str:
    sur = _lien_http(url)
    if sur is None:
        return _e(libelle)
    return (
        f'<a href="{_e(sur)}" rel="noopener noreferrer nofollow" target="_blank">'
        f"{_e(libelle)}</a>"
    )


def _lien_nvd(cve: str) -> str:
    return f"https://nvd.nist.gov/vuln/detail/{quote(cve)}"


def _metriques(candidat: Candidat) -> list[str]:
    """Les faits chiffrés du candidat, dans un ordre stable et lisible (anglais)."""
    lignes: list[str] = []
    if candidat.exploitation_active:
        lignes.append("Actively exploited (SSVC)")
    if candidat.automatable:
        lignes.append("Automatable (SSVC)")
    if candidat.kev:
        lignes.append("Listed in the CISA KEV catalog")
    if candidat.ransomware:
        lignes.append("Ransomware associated")
    if candidat.cvss is not None:
        lignes.append(f"CVSS {candidat.cvss:.1f}")
    if candidat.epss is not None:
        lignes.append(f"EPSS {candidat.epss * 100:.0f} %")
    if candidat.sources is not None:
        lignes.append(f"{candidat.sources} sources" if candidat.sources > 1 else "1 source")
    if candidat.ttps:
        lignes.append("MITRE ATT&CK: " + ", ".join(candidat.ttps))
    if candidat.produit:
        lignes.append(f"Targeted product: {candidat.produit}")
    return lignes


def _carte(candidat: Candidat) -> str:
    morceaux = [f"<h3>{_e(candidat.nom)}</h3>"]
    morceaux.append(f'<p class="faits">{_e(redaction.qualifier(candidat, avec_cvss=False))}</p>')
    metriques = _metriques(candidat)
    if metriques:
        morceaux.append(
            '<ul class="metriques">' + "".join(f"<li>{_e(m)}</li>" for m in metriques) + "</ul>"
        )
    if candidat.cves:
        liens = " · ".join(_a_facettes(_lien_nvd(cve), cve) for cve in candidat.cves)
        morceaux.append(f'<p class="cves">{liens}</p>')
    if candidat.lien:
        libelle = candidat.titre or "original article"
        morceaux.append(f'<p class="source">Source: {_a_facettes(candidat.lien, libelle)}</p>')
    return "<li>" + "".join(morceaux) + "</li>"


def _carte_alerte(alerte: AlertePubliee) -> str:
    """Une alerte immédiate livrée : titre, heure, source, CVE et liens de provenance."""
    titre_html = _e(alerte.titre)
    if alerte.lien:
        titre_html = _a_facettes(alerte.lien, alerte.titre)
    try:
        heure = datetime.fromisoformat(alerte.publiee_le.replace("Z", "+00:00")).strftime("%H:%M")
    except ValueError:  # pragma: no cover - le lecteur écarte déjà les dates invalides
        heure = ""
    meta = ["AI alert" if alerte.type == "ai" else "Immediate alert"]
    if heure:
        meta.append(heure)
    meta.append(alerte.source)
    if alerte.score is not None:
        meta.append(f"score {alerte.score}")
    if alerte.type == "ai" and alerte.gravite:
        meta.append(f"severity {alerte.gravite}")
    morceaux = [f"<h3>{titre_html}</h3>", f'<p class="alerte-meta">{_e(" · ".join(meta))}</p>']
    if alerte.resume:
        morceaux.append(f'<p class="resume-alerte">{_e(alerte.resume)}</p>')
    if alerte.cves:
        liens = " · ".join(_a_facettes(_lien_nvd(cve), cve) for cve in alerte.cves)
        morceaux.append(f'<p class="cves">{liens}</p>')
    if alerte.autres:
        sources = " · ".join(
            _a_facettes(lien, source) for source, lien in alerte.autres
        )
        morceaux.append(f'<p class="source">Also covered by: {sources}</p>')
    classe = "alerte-immediate ia" if alerte.type == "ai" else "alerte-immediate"
    return f'<li id="{_e(ancre_alerte(alerte.identifiant))}" class="{classe}">' + "".join(morceaux) + "</li>"


def _bloc_alertes(alertes: list[AlertePubliee] | tuple[AlertePubliee, ...]) -> list[str]:
    """La section « Immediate alerts today » en tête de page, ou son état vide explicite."""
    if not alertes:
        contenu = ['<p class="note">No immediate alert has been sent today.</p>']
    else:
        try:
            derniere = datetime.fromisoformat(
                alertes[0].publiee_le.replace("Z", "+00:00")
            ).strftime("%H:%M")
        except ValueError:  # pragma: no cover - le lecteur écarte déjà les dates invalides
            derniere = ""
        resume = f"{len(alertes)} immediate alert(s) delivered today"
        if derniere:
            resume += f", latest at {derniere} (Europe/Brussels)"
        contenu = [
            f'<p class="note">{_e(resume)}. Alerts delivered during the day, newest first. '
            "The complete daily report follows below.</p>",
            '<ol class="alertes-immediates">',
            *(_carte_alerte(alerte) for alerte in alertes),
            "</ol>",
        ]
    return [
        '<section id="alertes-immediates" aria-labelledby="alertes-immediates-titre">',
        '<h2 id="alertes-immediates-titre">Immediate alerts today</h2>',
        *contenu,
        "</section>",
    ]


def description_partage(journee: Journee) -> str:
    """Description courte (Open Graph, Twitter) : les chiffres puis les produits retenus."""
    noms = ", ".join(c.nom for c in journee.retenus)
    debut = (
        f"{journee.critiques} critical alerts out of {journee.total} on "
        f"{date_en(journee.date)}."
    )
    return f"{debut} {noms}." if noms else debut


def corriger_titres_du_rapport(rapport: str, journee: Journee) -> str:
    """Applique au rapport archivé les noms corrigés du digest (« CVE : ? ? »).

    Le rapport envoyé le 20/12 avant le correctif moteur porte encore des titres
    « CVE-…: ? ? » ; le digest du jour, lui, est réparé. On remplace le titre connu
    du top (nom du digest), puis on laisse le CVE seul pour les autres entrées sans
    nom — jamais « ? ? » dans la page publiée.
    """
    for candidat in journee.priorites:
        nom = candidat.nom
        if not candidat.cves or not nom or "?" in nom:
            continue
        for cve in candidat.cves:
            rapport = rapport.replace(f"{cve}: ? ?", html.escape(candidat.titre))
    return re.sub(r"(CVE-\d{4}-\d{4,}): \? \?(?=[ <])", r"\1", rapport)


def corps_du_rapport(texte: str) -> str | None:
    """Le contenu du ``<body>`` du rapport HTML du moteur, ou ``None`` s'il est absent.

    Le rapport complet (celui du mail) est réinséré sous la page compacte, à la même
    URL : même contenu, mêmes styles en ligne, aucune ressource externe.
    """
    if not isinstance(texte, str):
        return None
    trouve = re.search(r"<body[^>]*>(.*)</body\s*>", texte, re.IGNORECASE | re.DOTALL)
    if trouve is None:
        return None
    corps = trouve.group(1).strip()
    return corps or None


def produire_page(
    journee: Journee,
    url_public: str | None = None,
    rapport_html: str | None = None,
    alertes: list[AlertePubliee] | tuple[AlertePubliee, ...] | None = None,
) -> str:
    """Rend la page HTML autonome du jour (chaîne complète, terminée par un saut de ligne).

    ``rapport_html`` est le corps du rapport quotidien (celui du mail) : s'il est fourni,
    il est déroulé sous la page compacte, à la même URL. ``alertes``, fournie par l'appelant,
    place les alertes immédiates du jour au-dessus du rapport complet.
    """
    url_public = url_public or redaction.url_page(journee.date)
    titre = f"Cybersecurity watch, {date_en(journee.date)} — {NOM_PROGRAMME}"
    description = description_partage(journee)

    bloc_rapport: list[str] = []
    if rapport_html:
        rapport_html = assainir_rapport_html(rapport_html)
        bloc_rapport = [
            '<section id="rapport-complet">',
            "<h2>Full report of the day</h2>",
            '<p class="note">The complete daily report, as sent by e-mail. Its links open '
            "the original sources.</p>",
            '<div class="rapport-complet" style="margin-top:1rem;padding-top:.5rem;'
            'border-top:1px solid var(--trait)">',
            rapport_html,
            "</div>",
            "</section>",
        ]

    bloc_alertes = _bloc_alertes(alertes) if alertes is not None else []

    cartes = (
        "".join(_carte(c) for c in journee.retenus)
        if journee.retenus
        else '<li><p class="note">No priority was retained from the report of the day.</p></li>'
    )
    toutes = []
    for candidat in journee.priorites:
        details = redaction.qualifier(candidat, avec_cvss=False)
        badge = ""
        if candidat.exploitation_active:
            badge = ' <span class="pastille">actively exploited</span>'
        texte = f"{_e(candidat.nom)} — {_e(details)}{badge}"
        if candidat.lien:
            texte = _a_facettes(candidat.lien, candidat.nom) + f" — {_e(details)}{badge}"
        toutes.append(f"<li>{texte}</li>")
    if not toutes:
        toutes.append('<li class="note">The report of the day contains no priority.</li>')

    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            META_CSP,
            f"<title>{_e(titre)}</title>",
            f'<meta name="description" content="{_e(description)}">',
            f'<link rel="canonical" href="{_e(url_public)}">',
            '<meta property="og:type" content="article">',
            '<meta property="og:locale" content="en_US">',
            f'<meta property="og:site_name" content="{_e(NOM_PROGRAMME)}">',
            f'<meta property="og:title" content="{_e(titre)}">',
            f'<meta property="og:description" content="{_e(description)}">',
            f'<meta property="og:url" content="{_e(url_public)}">',
            f'<meta property="article:published_time" content="{_e(journee.date)}">',
            '<meta name="twitter:card" content="summary">',
            f'<meta name="twitter:title" content="{_e(titre)}">',
            f'<meta name="twitter:description" content="{_e(description)}">',
            f"<style>\n{_STYLE}\n</style>",
            "</head>",
            "<body>",
            "<main>",
            "<header>",
            f'<p class="marque"><a href="{_e(DEPOT_PROGRAMME)}" rel="noopener noreferrer">{_e(NOM_PROGRAMME)}</a> · Cybersecurity watch</p>',
            f"<h1>Report of {_e(date_en(journee.date))}</h1>",
            f'<p class="chiffres"><strong>{journee.critiques} critical alerts</strong> out of {journee.total} · {journee.cves} CVEs · {journee.importants} important alerts</p>',
            "</header>",
            *bloc_alertes,
            '<section aria-labelledby="risks">',
            _MARQUEUR_RAPPORT_RISQUES,
            '<ol class="risques">',
            cartes,
            "</ol>",
            "</section>",
            "<section>",
            "<h2>All priorities in today's report</h2>",
            '<ul class="priorites">',
            *toutes,
            "</ul>",
            "</section>",
            '<section id="method">',
            _MARQUEUR_RAPPORT_METHODE,
            f"<p>This page summarises the SecDailyBrief daily report of "
            f"{_e(date_en(journee.date))}. The retained products are chosen among the "
            "report's “Top priorities”: first those whose CVE is marked "
            "“actively exploited” (SSVC), then ranked by KEV, ransomware, automatability, "
            "CVSS, EPSS, number of sources and a weighting for infrastructure components "
            "(gateway, email, firewall, VPN, backup, identity, network edge…). "
            "Two lines for the same product are merged and at most three products are kept.</p>",
            "<p>The figures (CVSS, EPSS, KEV, SSVC, ransomware) are those of the report and "
            "its caches of the day; none is estimated. The ranking orders the information "
            "to watch: it does not predict an attack or destruction.</p>",
            "</section>",
            *bloc_rapport,
            "<footer>",
            f'<p>{_e(NOM_PROGRAMME)} — daily cybersecurity watch. Program, code and releases: '
            f'{_a_facettes(DEPOT_PROGRAMME, "github.com/itsanewborn-GIT/SecDailyBrief")}.</p>',
            f'<p class="note">Standalone page of {_e(journee.date)} · <a href="./index.html">all pages</a></p>',
            "</footer>",
            "</main>",
            "</body>",
            "</html>",
            "",
        ]
    )


def produire_page_alertes(
    jour: str,
    alertes: list[AlertePubliee] | tuple[AlertePubliee, ...],
    url_public: str | None = None,
) -> str:
    """Page du jour avant l'arrivée du rapport : alertes en tête, rapport annoncé plus bas.

    Le passage quotidien remplace ensuite ce fichier par la page complète à la même URL.
    """
    url_public = url_public or redaction.url_page(jour)
    titre = f"Cybersecurity alerts, {date_en(jour)} — {NOM_PROGRAMME}"
    description = f"{len(alertes)} immediate alert(s) sent on {date_en(jour)}. The full report follows below."
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            MARQUEUR_PAGE_ALERTES,
            META_CSP,
            f"<title>{_e(titre)}</title>",
            f'<meta name="description" content="{_e(description)}">',
            f'<link rel="canonical" href="{_e(url_public)}">',
            '<meta property="og:type" content="website">',
            '<meta property="og:locale" content="en_US">',
            f'<meta property="og:site_name" content="{_e(NOM_PROGRAMME)}">',
            f'<meta property="og:title" content="{_e(titre)}">',
            f'<meta property="og:description" content="{_e(description)}">',
            f'<meta property="og:url" content="{_e(url_public)}">',
            '<meta name="twitter:card" content="summary">',
            f'<meta name="twitter:title" content="{_e(titre)}">',
            f'<meta name="twitter:description" content="{_e(description)}">',
            f"<style>\n{_STYLE}\n</style>",
            "</head>",
            "<body>",
            "<main>",
            "<header>",
            f'<p class="marque"><a href="{_e(DEPOT_PROGRAMME)}" rel="noopener noreferrer">{_e(NOM_PROGRAMME)}</a> · Cybersecurity watch</p>',
            f"<h1>Cybersecurity alerts, {_e(date_en(jour))}</h1>",
            "</header>",
            *_bloc_alertes(alertes),
            '<section id="rapport-complet">',
            "<h2>Full report of the day</h2>",
            f'<p class="note">{_ANCIEN_MARQUEUR_PAGE_ALERTES} '
            "once it is published. Keep this link: it is updated in place.</p>",
            "</section>",
            "<footer>",
            f'<p>{_e(NOM_PROGRAMME)} — daily cybersecurity watch. Program, code and releases: '
            f'{_a_facettes(DEPOT_PROGRAMME, "github.com/itsanewborn-GIT/SecDailyBrief")}.</p>',
            f'<p class="note">Standalone page of {_e(jour)} · <a href="./index.html">all pages</a></p>',
            "</footer>",
            "</main>",
            "</body>",
            "</html>",
            "",
        ]
    )


def est_page_alertes(contenu: str) -> bool:
    """Vrai pour une page d'annonce d'alertes, y compris le format d'avant le marqueur meta.

    Une page complète qui citerait par hasard le texte d'attente reste distinguée par les
    titres de son rapport (``Risks to watch`` et ``Method``).
    """
    if MARQUEUR_PAGE_ALERTES in contenu:
        return True
    return (
        _ANCIEN_MARQUEUR_PAGE_ALERTES in contenu
        and _MARQUEUR_RAPPORT_RISQUES not in contenu
        and _MARQUEUR_RAPPORT_METHODE not in contenu
    )


def produire_index(dates: list[str], url_base: str | None = None) -> str:
    """Index des pages sociales déjà générées (dates ISO, les plus récentes d'abord)."""
    base = url_base or redaction.URL_PAGE.replace("/{jour}.html", "/")
    if not base.endswith("/"):
        base += "/"
    lignes = []
    for jour in sorted(set(dates), reverse=True):
        lignes.append(f'<li><a href="./{_e(jour)}.html">{_e(date_en(jour))}</a></li>')
    if not lignes:
        lignes.append("<li>No pages yet.</li>")
    return "\n".join(
        [
            "<!doctype html>",
            '<html lang="en">',
            "<head>",
            '<meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            META_CSP,
            f"<title>Daily pages — {_e(NOM_PROGRAMME)}</title>",
            '<meta name="description" content="Daily pages of the SecDailyBrief watch on X and Bluesky.">',
            f'<link rel="canonical" href="{_e(base)}">',
            f"<style>\n{_STYLE}\n</style>",
            "</head>",
            "<body>",
            "<main>",
            f'<p class="marque"><a href="{_e(DEPOT_PROGRAMME)}">{_e(NOM_PROGRAMME)}</a> · Cybersecurity watch</p>',
            "<h1>Daily pages</h1>",
            '<p class="note">Each page lists the priority vulnerabilities of the day, their sources and the selection method.</p>',
            '<ul class="priorites">',
            *lignes,
            "</ul>",
            "<footer>",
            f'<p>Program, code and releases: {_a_facettes(DEPOT_PROGRAMME, "github.com/itsanewborn-GIT/SecDailyBrief")}.</p>',
            "</footer>",
            "</main>",
            "</body>",
            "</html>",
            "",
        ]
    )
