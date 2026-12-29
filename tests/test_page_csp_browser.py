"""Vérification de la CSP en Chromium sur une vraie page générée."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from aide import candidat, journee
from secdailybrief_social import page


def test_chromium_applique_la_csp_de_la_page_generee():
    logo = page.LOGOS_PARTAGE[0]
    html = page.produire_page(
        journee(retenus=[candidat(nom="CSP test")]),
        rapport_html=(
            '<p style="color:#123456">Inline style probe</p>'
            f'<img src="{logo}" alt="Allowed CSP logo">'
        ),
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            contenu = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(contenu)))
            self.end_headers()
            self.wfile.write(contenu)

        def log_message(self, _format, *_args):
            pass

    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    fil = Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    sorties_reseau = []
    logos_interceptes = []

    try:
        with sync_playwright() as playwright:
            navigateur = playwright.chromium.launch(headless=True)
            try:
                contexte = navigateur.new_context()
                onglet = contexte.new_page()
                onglet.add_init_script(
                    """
                    window.__cspViolations = [];
                    document.addEventListener("securitypolicyviolation", event => {
                      window.__cspViolations.push({
                        blockedURI: event.blockedURI,
                        effectiveDirective: event.effectiveDirective
                      });
                    }, true);
                    """
                )

                def intercepter(route):
                    url = urlsplit(route.request.url)
                    if (
                        url.scheme == "http"
                        and url.hostname == "127.0.0.1"
                        and url.port == serveur.server_port
                    ):
                        route.continue_()
                    elif route.request.url == logo:
                        logos_interceptes.append(route.request.url)
                        route.fulfill(
                            status=200,
                            content_type="image/svg+xml",
                            body='<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>',
                        )
                    else:
                        sorties_reseau.append(route.request.url)
                        route.abort()

                onglet.route("**/*", intercepter)
                onglet.goto(f"http://127.0.0.1:{serveur.server_port}/", wait_until="load")
                onglet.evaluate(
                    """
                    () => {
                      const script = document.createElement("script");
                      script.textContent = "window.__inlineScriptRan = true";
                      document.body.appendChild(script);

                      const target = Array.from(
                        document.querySelectorAll("p")
                      ).find(element =>
                        element.textContent === "Inline style probe"
                      );
                      target.setAttribute(
                        "onclick", "window.__inlineHandlerRan = true"
                      );
                      target.click();

                      const image = document.createElement("img");
                      image.id = "image-interdite";
                      image.src = "https://evil.example/not-allowed.png";
                      document.body.appendChild(image);
                    }
                    """
                )
                onglet.wait_for_function(
                    """
                    () => {
                      const events = window.__cspViolations;
                      const inlineScripts = events.filter(event =>
                        event.blockedURI === "inline"
                        && event.effectiveDirective.startsWith("script-src")
                      );
                      const refusedImage = events.some(event =>
                        event.effectiveDirective === "img-src"
                        && event.blockedURI ===
                          "https://evil.example/not-allowed.png"
                      );
                      return inlineScripts.length >= 2 && refusedImage;
                    }
                    """,
                    timeout=5000,
                )
                onglet.wait_for_function(
                    """
                    () => document.querySelector(
                      'img[alt="Allowed CSP logo"]'
                    ).naturalWidth === 1
                    """,
                    timeout=5000,
                )
                resultat = onglet.evaluate(
                    """
                    () => ({
                      scriptRan: Boolean(window.__inlineScriptRan),
                      handlerRan: Boolean(window.__inlineHandlerRan),
                      styleColor: getComputedStyle(
                        Array.from(document.querySelectorAll("p")).find(element =>
                          element.textContent === "Inline style probe"
                        )
                      ).color,
                      refusedImageWidth: document.getElementById(
                        "image-interdite"
                      ).naturalWidth,
                      violations: window.__cspViolations
                    })
                    """
                )

                assert not resultat["scriptRan"]
                assert not resultat["handlerRan"]
                assert resultat["styleColor"] == "rgb(18, 52, 86)"
                assert resultat["refusedImageWidth"] == 0
                assert not any(
                    event["blockedURI"] == logo for event in resultat["violations"]
                )
                assert logos_interceptes == [logo]
                assert sorties_reseau == []
            finally:
                navigateur.close()
    finally:
        serveur.shutdown()
        serveur.server_close()
        fil.join(timeout=5)
