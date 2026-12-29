# Sécurité — SecDailyBrief-social

Dépôt **privé** (local au 19 décembre 2026). Il ne contient aucun secret : les
identifiants de publication viennent uniquement de l'environnement.

- Ne mettez jamais un jeton, un mot de passe d'application ou un mot de passe principal
  dans un fichier suivi, un argument de commande ou une sortie JSON.
- Bluesky : mot de passe d'application dédié, jamais le mot de passe principal.
- X : jeton OAuth 2.0 utilisateur (portée `tweet.write`) ; jamais le mot de passe ou
  des cookies du compte.
- Les destinations de publication sont `https://bsky.social` (XRPC) et
  `https://api.x.com/2/tweets` ; redirections refusées, réponses bornées (1 Mio,
  délai 30 s).
- Pour les liens courts des alertes, le script envoie uniquement l’URL publique de la page
  du jour avec l’ancre de la première alerte à `https://is.gd/create.php`, puis retombe sur
  l’URL complète si le service échoue. Aucun secret n’est envoyé au raccourcisseur.
- Depuis le 27 décembre 2026, le HTML du rapport du moteur est traité comme une donnée non
  fiable : `page.assainir_rapport_html()` le filtre avec `nh3==0.3.8` (listes blanches de
  balises, attributs et propriétés CSS). Le balisage est analysé par nh3, pas par une regex.
  Après cette analyse, les valeurs `src` sont limitées à la liste exacte des quatre logos
  officiels sur l'origine actuelle et l'ancienne, et le raccourci couleur
  `background:#rrggbb` est réécrit en `background-color:#rrggbb` ; toute autre valeur
  `background` est retirée. Les schémas actifs des liens sont limités à http(s) ; les liens
  relatifs du rapport restent permis. Les images sont limitées aux logos de partage
  officiels et les liens
  reçoivent `rel="noopener noreferrer"`. Les pages portent une CSP `default-src 'none'`,
  `script-src 'none'`, `style-src 'unsafe-inline'` et un `img-src` limité aux logos.
- SOC-02 (27 décembre 2026) : `pages._git()` transmet à Git et à ses hooks une copie de
  l'environnement sans aucune variable `SECD_SOCIAL_*`. Les identifiants de publication
  Bluesky/X restent donc dans le processus Python qui les utilise, pas dans les sous-processus
  Git. C'est un durcissement local : aucun chemin sans accès local préalable n'est démontré.
- SOC-03 (27 décembre 2026) : les clés `cve:` lues dans `alertes_envoyees.json` sont validées
  par `CVE-[0-9]{4}-[0-9]{4,}` en correspondance complète, chiffres ASCII uniquement. L'ID est
  borné à 32 caractères (36 pour la clé `cve:` complète) et canonicalisé dans `lire_cles()`.
  Une clé invalide, un saut de ligne ou un identifiant trop long ne peut plus forger une
  ligne de post ni déclencher le repli sans CVE.

Signaler un problème : ouvrir une discussion privée avec le mainteneur du dépôt
`itsanewborn-GIT/SecDailyBrief`. La fiche de six questions et les mesures sont dans
[`docs/DECISIONS.md`](docs/DECISIONS.md).
