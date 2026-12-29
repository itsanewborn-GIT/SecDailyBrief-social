"""Page du jour : le rapport complet du mail est déroulé sous la page compacte, même URL."""

from __future__ import annotations

import re

from aide import candidat, journee
from secdailybrief_social import cli, page


def test_corps_du_rapport_extrait_le_body():
    html = "<html><head><title>x</title></head><body><h1>Rapport</h1><p>ok</p></body></html>"
    assert page.corps_du_rapport(html) == "<h1>Rapport</h1><p>ok</p>"
    assert page.corps_du_rapport("pas de body") is None
    assert page.corps_du_rapport("<body>   </body>") is None
    assert page.corps_du_rapport(None) is None


def test_la_page_compacte_deroule_le_rapport_complet_sous_les_cartes():
    j = journee(retenus=[candidat(nom="Alpha", exploitation_active=True)])
    sans = page.produire_page(j)
    avec = page.produire_page(j, rapport_html="<h1>RAPPORT COMPLET</h1>")

    assert "RAPPORT COMPLET" not in sans
    assert 'id="rapport-complet"' not in sans
    assert 'id="rapport-complet"' in avec
    assert "Full report of the day" in avec
    assert "<h1>RAPPORT COMPLET</h1>" in avec
    # la page compacte (cartes, méthode, OG, canonique) reste au-dessus
    assert avec.index("Risks to watch") < avec.index('id="rapport-complet"')
    assert avec.index('id="method"') < avec.index('id="rapport-complet"')
    assert '<meta property="og:title"' in avec
    assert '<link rel="canonical"' in avec
    # même en-tête et même URL que la version sans rapport
    assert '<link rel="canonical" href="https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html">' in avec


def test_build_incorpore_le_rapport_html_archive_du_jour(tmp_path, donnees_19):
    args = [
        "--donnees", str(donnees_19), "--date", "2026-12-19",
        "--etat", str(tmp_path / "state" / "publications.json"),
        "--sortie", str(tmp_path / "site"), "build",
    ]
    assert cli.main(args) == 0
    sans = (tmp_path / "site" / "social" / "2026-12-19.html").read_text(encoding="utf-8")
    assert "RAPPORT-COMPLET-TEST" not in sans

    (donnees_19 / "archive" / "2026-12-19.html").write_text(
        "<html><body><p>RAPPORT-COMPLET-TEST</p></body></html>", encoding="utf-8"
    )
    assert cli.main(args) == 0
    avec = (tmp_path / "site" / "social" / "2026-12-19.html").read_text(encoding="utf-8")
    assert "RAPPORT-COMPLET-TEST" in avec
    assert 'id="rapport-complet"' in avec
    assert len(avec) > len(sans)

def test_les_titres_point_interrogation_du_rapport_archive_sont_corriges():
    j = journee(
        priorites=[candidat(
            cves=("CVE-2026-110631",), nom="Komodo through 2.3.4",
            titre="CVE-2026-110631: Komodo through 2.3.4")],
        retenus=[],
    )
    texte = "<p>CVE-2026-110631: ? ?</p><p>CVE-2025-53607: ? ?</p>"
    corrige = page.corriger_titres_du_rapport(texte, j)
    assert "CVE-2026-110631: Komodo through 2.3.4" in corrige
    assert "CVE-2025-53607" in corrige
    assert "? ?" not in corrige


def test_un_titre_hostile_du_digest_est_echappe_dans_le_rapport_archive():
    j = journee(
        priorites=[candidat(
            cves=("CVE-2026-110631",), nom="Produit",
            titre='CVE-2026-110631: <img src=x onerror=alert(1)>')],
        retenus=[],
    )

    corrige = page.corriger_titres_du_rapport(
        "<p>CVE-2026-110631: ? ?</p>", j)

    assert "<img src=x" not in corrige
    assert "&lt;img src=x onerror=alert(1)&gt;" in corrige


def test_le_html_du_rapport_est_assaini_au_sink_sans_casser_le_rapport_legitime():
    hostile = (
        '<div id="sdb-archive-banner" role="note" style="background:#fff7d6;color:#333">'
        '<h1 style="color:#d9534f;border-bottom:2px solid #d9534f;text-align:center">'
        'Rapport légitime</h1>'
        '<script>PREUVE-SCRIPT</script>'
        '<iframe src="https://evil.example/cadre">PREUVE-CADRE</iframe>'
        '<base href="https://evil.example/">'
        '<p onclick="alert(PREUVE-CLIC)" '
        'style="margin-bottom:10px;position:fixed;background:url(https://evil.example/pixel)">'
        'Texte conservé</p>'
        '<a href="javascript:alert(PREUVE-JS)" target="_blank" rel="opener">Lien interdit</a>'
        '<a href="https://example.com" target="_top" rel="opener" '
        'style="color:#0275d8;text-decoration:none">Lien légitime</a>'
        '<img src="https://evil.example/x.png" alt="Image interdite" '
        'onerror="alert(PREUVE-IMAGE)" style="border:0">'
        '<img src="https://itsanewborn-git.github.io/SecDailyBrief/social/logos/x.png" '
        'width="20" height="20" alt="X" '
        'style="border:0;vertical-align:middle;margin:0 2px">'
        '<img src="https://hormerty.github.io/SecDailyBrief/social/logos/bluesky.png" '
        'width="20" height="20" alt="Bluesky">'
        '<img src="https://itsanewborn-git.github.io/SecDailyBrief/social/logos/tracking.png" '
        'alt="Nom non publié">'
        '</div>'
    )
    j = journee(retenus=[candidat(nom="Alpha")])
    sortie = page.produire_page(j, rapport_html=hostile)

    # Le sink n'accepte plus les vecteurs actifs ni les ressources arbitraires.
    for interdit in (
        "<script", "<iframe", "<base", "PREUVE-SCRIPT", "PREUVE-CADRE",
        "onclick=", "onerror=", "javascript:", "evil.example", "position:fixed", "tracking.png",
    ):
        assert interdit not in sortie
    assert 'rel="opener"' not in sortie
    assert 'target="_top"' not in sortie

    # Un rapport légitime reste riche : titres, styles utiles, couleur de fond, liens et logos.
    assert '<h1 style="color:#d9534f;border-bottom:2px solid #d9534f;text-align:center">' in sortie
    assert 'style="margin-bottom:10px"' in sortie
    assert ">Texte conservé<" in sortie
    assert 'style="background-color:#fff7d6;color:#333"' in sortie
    assert 'href="https://example.com"' in sortie
    assert 'target="_blank"' in sortie
    assert 'rel="noopener noreferrer"' in sortie
    assert 'style="color:#0275d8;text-decoration:none"' in sortie
    assert (
        'src="https://itsanewborn-git.github.io/SecDailyBrief/social/logos/x.png" '
        'width="20" height="20" alt="X" style="border:0;vertical-align:middle;margin:0 2px"'
        in sortie
    )
    assert 'src="https://hormerty.github.io/SecDailyBrief/social/logos/bluesky.png"' in sortie


def test_la_csp_autorise_style_inline_et_logos_mais_aucun_script():
    j = journee(retenus=[candidat(nom="Alpha")])
    pages = (
        page.produire_page(j, rapport_html='<p style="color:#333">Texte</p>'),
        page.produire_page_alertes("2026-12-19", []),
        page.produire_index(["2026-12-19"]),
    )
    for sortie in pages:
        metas = re.findall(
            r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', sortie
        )
        assert len(metas) == 1
        directives = dict(part.split(" ", 1) for part in metas[0].split("; "))
        assert set(directives) == {
            "default-src",
            "script-src",
            "object-src",
            "style-src",
            "img-src",
            "base-uri",
            "form-action",
        }
        assert directives["default-src"] == "'none'"
        assert directives["script-src"] == "'none'"
        assert directives["object-src"] == "'none'"
        assert directives["style-src"] == "'unsafe-inline'"
        assert directives["img-src"] == " ".join((
            "https://itsanewborn-git.github.io/SecDailyBrief/social/logos/x.png",
            "https://itsanewborn-git.github.io/SecDailyBrief/social/logos/bluesky.png",
            "https://itsanewborn-git.github.io/SecDailyBrief/social/logos/telegram.png",
            "https://itsanewborn-git.github.io/SecDailyBrief/social/logos/discord.png",
            "https://hormerty.github.io/SecDailyBrief/social/logos/x.png",
            "https://hormerty.github.io/SecDailyBrief/social/logos/bluesky.png",
            "https://hormerty.github.io/SecDailyBrief/social/logos/telegram.png",
            "https://hormerty.github.io/SecDailyBrief/social/logos/discord.png",
        ))
        assert directives["base-uri"] == "'none'"
        assert directives["form-action"] == "'none'"
        assert "*" not in metas[0]


def test_la_csp_et_l_assainisseur_sont_presents_meme_avec_un_rapport_hostile():
    j = journee(retenus=[candidat(nom="Alpha")])
    sortie = page.produire_page(
        j,
        rapport_html=(
            '<meta http-equiv="Content-Security-Policy" content="script-src *">'
            '<p style="background:#fff7d6">Rapport</p>'
        ),
    )
    assert sortie.count('http-equiv="Content-Security-Policy"') == 1
    assert "script-src *" not in sortie
    assert "background-color:#fff7d6" in sortie
