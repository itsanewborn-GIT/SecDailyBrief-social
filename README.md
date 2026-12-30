# SecDailyBrief-social

Le post quotidien des failles prioritaires du rapport **SecDailyBrief**, sur **X**,
**Bluesky**, **Discord** et **Telegram**, avec sa page HTML publique du jour — **textes en
anglais** (décision de l'utilisateur du 19 décembre 2026 : toucher plus de monde ; la
documentation reste en français).

## État au 29 décembre 2026 (clôture)

- Dépôt public **`itsanewborn-GIT/SecDailyBrief-social`**, branche par défaut `main`,
  historique public propre ouvert le 29 décembre 2026. L'ancien dépôt privé, son historique
  et ses PR sont conservés dans l'archive privée
  `itsanewborn-GIT/SecDailyBrief-social-archive-2026-12-29` ; aucune réécriture de l'ancien
  historique.
- **Pages publiées** du 19 au 29 décembre 2026 sur GitHub Pages du dépôt programme :
  <https://itsanewborn-git.github.io/SecDailyBrief/social/> (branche `gh-pages` de
  `itsanewborn-GIT/SecDailyBrief`, clone local
  `D:\Security Code GitHub\SecDailyBrief-pages`). Les pages et l'exemple
  `exemples/2026-12-19/` ont été reconstruits avec le code courant, puis contrôlés pour la
  CSP, l'assainissement, les logos et la conservation du contenu.
- Dates du 19 au 22 décembre : les rapports sources ne sont plus dans la rétention de sept
  jours ; les données des cartes et le rapport complet sont relus depuis les pages publiées
  d'origine. Dates du 23 au 29 : reconstruction depuis les archives locales. La page du 23
  remplace le rapport « LOCAL PREVIEW — NOTHING SENT » par le rapport archivé réellement
  envoyé ; les liens de l'ancien compte pointent vers les nouveaux dépôts publics.
- **Bluesky branché**, X sans jeton, et **Discord et Telegram pris en charge** par les
  clients de publication ; leurs secrets éventuels restent dans l'environnement hors dépôt.
  Aucun envoi réel n'a été déclenché pour ces deux nouveaux canaux. Les deux tâches
  planifiées `SecDailyBrief-social-Jour` et `SecDailyBrief-social-Alerte` restent
  **Disabled** ; la tâche de page seule ajoutée le 30 décembre est décrite ci-dessous.
- **356 tests**, `ruff` propre ; vérification CSP réelle dans Chromium et contrôle de
  conservation effectués avec la suite du 30 décembre 2026.

## Publication automatique des pages (30 décembre 2026)

- **Constat.** Les alertes immédiates de l'application pointent la page publique du jour
  (`social/AAAA-MM-JJ.html#alerte-…`). Les deux tâches Social historiques étant
  désactivées depuis le 25 décembre, la page du 30 n'avait pas été publiée et son ancre
  répondait 404. La page manquante et l'index ont été reconstruits et publiés dans
  `gh-pages` (commit `bbbd60c`), sans post Social et sans modifier
  `state/publications.json`.
- **Commande `pages`.** Elle régénère la page du jour puis l'index, et les pousse sur
  `gh-pages` sauf avec `--sans-page`. Elle ne charge pas `…-secrets\env.cmd`, n'appelle
  aucun client de réseau social et n'écrit pas l'état d'idempotence. Elle lit les alertes
  réellement livrées (`alertes_publiees.json`) et le rapport archivé ; avant le rapport,
  elle crée la page autonome des alertes. Sans alerte, rapport ou page existante, elle
  ne crée rien. Si le rapport devient illisible, une page complète déjà présente est
  conservée telle quelle, puis l'index et la publication suivent ; elle n'est pas
  remplacée par la page d'annonce des alertes. Les pages d'annonce de l'ancien format
  sont reconnues et régénérées avec les alertes courantes.
- **Index complet.** Les dates de l'index sont l'union des pages du dossier local et de
  celles déjà présentes dans `social/` du clone `gh-pages` : un dossier local incomplet
  ne rétrécit plus l'index. Les noms de fichiers qui ne sont pas de vraies dates
  `AAAA-MM-JJ` sont ignorés.
- **Tâche.** `SecDailyBrief-social-Pages` exécute `outils\tache_pages.cmd` toutes les
  5 minutes pour republier la page dès que les alertes livrées ou le rapport changent.
  Elle ne remplace pas les deux tâches historiques, qui restent **Disabled**. Les
  alertes immédiates de l'application restent actives sur leurs canaux configurés.

## Ce que fait le dépôt

1. Il lit le rapport **déjà produit** par SecDailyBrief, en lecture seule :
   `<données>/archive/YYYY-MM-DD.txt` (le rapport texte envoyé), la table `cves` de
   `<données>/stats.db` (CVSS, EPSS, KEV, ransomware, produit) et
   `<données>/ssvc_cache.json` (décisions SSVC du CISA). Aucune collecte n'est refaite.
   **Source unique** : le moteur écrit `partage.json` (sélection, faits, textes et
   variantes) au moment du rapport ; ce dépôt le lit en priorité. Avant usage, les deux
   blocs de texte (texte, poids, limite, nombre d'éléments, indicateur CVSS et variante)
   sont validés ensemble, avec types et bornes stricts, puis chaque texte est mesuré avec
   la règle du réseau. Les champs chaîne des candidats (titre, nom, produit, lien, CVE et
   TTP) doivent être encodables en UTF-8, et CVSS/EPSS doivent être finis. Un champ candidat
   invalide invalide tout le digest et déclenche la lecture historique. En revanche, un
   bloc de texte invalide écarte seulement les textes du digest : les compteurs et candidats
   valides du digest sont conservés, et les deux textes sont recalculés par les composeurs
   historiques. Un digest absent, d'un autre jour, ou dont les compteurs ou les candidats
   sont invalides, suit la lecture historique (rapports antérieurs au 19 décembre au soir).
2. Il regroupe les lignes « TOP PRIORITIES TODAY » qui désignent le même produit, les
   classe selon une règle explicite (ci-dessous) et en retient trois au plus.
3. Il rédige les textes **en anglais** : **X** (280 caractères pondérés, URL = 23),
   **Bluesky** (300 selon la mesure NFC locale partagée, sans marques combinantes,
   liens en facettes), **Discord** (2 000 unités UTF-16) et **Telegram** (4 096 unités
   UTF-16). Les textes X et Bluesky du `partage.json` du moteur sont repris après
   revalidation ; Discord et Telegram sont composés par le même assembleur avec leurs
   propres limites. La mesure Bluesky n'implémente pas complètement UAX #29 : les
   séquences combinantes atypiques restent hors garantie et elle ne prétend pas
   reproduire le comptage du PDS. La limite locale mesurée n'est jamais franchie ; la
   dégradation est décrite plus bas.
4. Il écrit la page HTML autonome du jour, **en anglais** : compteurs, faits, CVE,
   source de chaque élément, toutes les priorités du rapport, méthode, lien vers le
   dépôt du programme, balises Open Graph / Twitter (`og:locale en_US`). Aucune
   ressource externe (CSS en ligne, pas de script).
   Depuis le 20 décembre, elle déroule aussi le **rapport complet du mail** (corps
   `<body>` de `archive/<jour>.html`) sous la méthode, à la même URL ; les titres
   « CVE-…: ? ? » hérités d'un rapport archivé avant le correctif moteur sont remplacés
   (nom corrigé du digest s'il existe, sinon le CVE seul).
   Depuis le 22 décembre, la page place en tête **Immediate alerts today** (alertes
   réellement livrées, lues dans `alertes_publiees.json` du moteur, les plus récentes
   d'abord) puis le reste du rapport. Chaque passage d'alertes réécrit et republie ce même
   fichier avant les posts, même sans nouvelle alerte ; avant le rapport du matin, une
   page autonome d'alertes existe déjà et annonce le rapport sur la même URL.
   Chaque carte porte une ancre `#alerte-<CVE>` (ou identifiant d’avis/IA) et la page
   affiche le nombre d’alertes livrées et l’heure de la plus récente. Les partages
   d’alertes visent directement cette ancre ; le HTML est régénéré à chaque passage.
   Depuis le 23 décembre, chaque carte d'alerte dont le moteur connaît un résumé court
   (`resume`, 240 caractères au plus) l'affiche entre ses métadonnées et ses CVE ; un
   ancien historique sans ce champ reste lisible sans erreur.
   Depuis le 27 décembre, le corps HTML du rapport est **assaini au point d'insertion**
   par `nh3==0.3.8` (Ammonia) avec listes blanches de balises, attributs et propriétés CSS.
   Les scripts et contenus actifs sont supprimés, les schémas actifs des liens limités à http(s),
   les images aux trois logos de partage (X, Bluesky, Telegram) des deux origines officielles,
   et les liens reçoivent `rel="noopener noreferrer"` ; Discord est un lien texte, sans image ;
   les liens relatifs du rapport sont conservés.
   Les styles utiles au rapport sont conservés. Les pages
   portent aussi une CSP sans script, avec styles en ligne et logos autorisés.
5. Il publie la page sur GitHub Pages (branche `gh-pages` du dépôt programme, clone
   local `SecDailyBrief-pages`) puis les posts, avec un **état d'idempotence par jour et
   par réseau**. Un jour déjà publié ne repart pas ; une issue incertaine n'est jamais
   renvoyée à l'aveugle.
6. Toutes les heures, il lit les **alertes nouvelles** du moteur
   (`alertes_envoyees.json` + lignes `major` de `journal.log`) et poste un message compact
   par lot, en anglais, sur les réseaux configurés (X, Bluesky, Discord, Telegram), avec
   la même idempotence. Chaque alerte y tient sur une ligne
   `KEV CVE-… :` ou `CVE-… :` suivie de quatre ou cinq mots-clés ; plusieurs tiennent
   dans un même post grâce au lien court `is.gd` (repli sur l'URL complète si le service
   manque). Il met aussi à jour la page du jour avec les alertes livrées.
   La commande `pages` sépare cette mise à jour de page de l'envoi des posts : elle
   n'utilise aucun secret Social et ne touche pas à l'état d'idempotence.

## Essai local (après préparation : aucun appel réseau ni écriture d'état)

Depuis la racine du dépôt, avec le Python de l'application
(`D:\Security Code GitHub\SecDailyBrief\.venv\Scripts\python.exe`). Installer d'abord la
dépendance d'exécution `nh3==0.3.8` déclarée dans `pyproject.toml` (pytest et ruff sont déjà
dans ce venv). Cette installation télécharge depuis PyPI ; les commandes d'essai ci-dessous
n'appellent ensuite aucun réseau :

```powershell
& "D:\Security Code GitHub\SecDailyBrief\.venv\Scripts\python.exe" -m pip install "nh3==0.3.8"
```

Les commandes d'essai :

```powershell
$env:PYTHONPATH = "D:\Security Code GitHub\SecDailyBrief-social\src"

# les textes, leur mesure et la variante retenue
python -m secdailybrief_social --date 2026-12-19 apercu

# page HTML, textes .txt, résumé .json et index dans site/social/
python -m secdailybrief_social --date 2026-12-19 build

# simulation d'une publication Bluesky : ni réseau, ni état, ni verrou
python -m secdailybrief_social --date 2026-12-19 publier --reseau bluesky --dry-run

# simulation du passage quotidien (page + posts) et du passage d'alertes
python -m secdailybrief_social quotidien --dry-run
python -m secdailybrief_social alertes --dry-run

# page et index du jour, sans aucun post, sans état et sans pousser
python -m secdailybrief_social --date 2026-12-19 pages --sans-page
```

Options globales (avant la commande) : `--donnees` (défaut `D:\SecDailyBrief-data`),
`--date` (défaut : le jour à Bruxelles), `--etat` (défaut
`state/publications.json` dans le dépôt), `--sortie` (défaut `site`), `--pages`
(défaut `D:\Security Code GitHub\SecDailyBrief-pages`).

### Sortie produite

```
site/social/
  2026-12-19.html        page publique autonome (gabarit GitHub Pages : /social/)
  2026-12-19.x.txt       texte X (253/280 pondérés le 19/12)
  2026-12-19.bluesky.txt texte Bluesky (295/300 caractères le 19/12)
  2026-12-19.discord.txt texte Discord
  2026-12-19.telegram.txt texte Telegram
  2026-12-19.json        résumé structuré : compteurs, retenus, textes, variantes
  index.html             index des pages déjà générées
```

Le 19 décembre 2026, le texte X généré (en anglais) est :

```text
Today: 92 critical alerts / 412. Infra risk:
- Barracuda ESG: actively exploited, logs erasable (CVSS 9.8)
- Mitel MiCollab/MiVoice: actively exploited (CVSS 9.9)
- Langflow: automatable RCE
Details: https://itsanewborn-git.github.io/SecDailyBrief/social/2026-12-19.html
Code: github.com/itsanewborn-GIT/SecDailyBrief
```

C'est la traduction exacte de l'exemple validé en français (« Cela me semble idéal »).
Le texte Bluesky du même jour tient en 295 caractères : les mentions `(CVSS …)` sont
retirées pour tenir dans la limite de 300 (elles restent sur la page HTML).

Une copie versionnée de cette sortie du 19 décembre (page, textes, résumé JSON)
se trouve dans [`exemples/2026-12-19/`](exemples/2026-12-19/) ; elle se régénère avec
`build`.

## Règle de sélection (validée par l'utilisateur le 19 décembre 2026)

Point de départ : uniquement les lignes « TOP PRIORITIES TODAY » du rapport du jour.

1. **Regroupement.** Deux lignes qui désignent le même produit sont réunies
   (« Mitel MiCollab » et « Mitel MiCollab and MiVoice ») : on garde le CVSS le plus haut,
   on réunit CVE, KEV, signaux SSVC et sources. Le nom vient de l'entrée la plus grave.
2. **Score de classement** (ce n'est ni une probabilité ni une gravité officielle) :

   | Signal | Points |
   |---|---:|
   | exploitation active (SSVC) | 100 |
   | CVSS ≥ 9 (24) · ≥ 7 (12) | 24 / 12 |
   | ransomware | 20 |
   | automatisation (SSVC « automatable ») | 15 |
   | KEV (CISA) | 10 |
   | EPSS ≥ 50 % | 8 |
   | au moins 3 sources | 3 |
   | composant d'infrastructure (passerelle, messagerie, pare-feu, VPN, sauvegarde, identité, bord de réseau, OT…) | 18 |

3. **Ordre.** Score décroissant, puis rang dans le rapport (à égalité).
4. **Plafond.** Trois produits. Si aucune exploitation active n'est signalée, le même
   score s'applique quand même : le post ne prétend jamais qu'une faille va « détruire »
   une infrastructure.

Le 19 décembre, le classement obtenu est Barracuda ESG (153), Mitel MiCollab/MiVoice
(137), Langflow (133), puis Adobe ColdFusion (39, écarté par le plafond). ColdFusion est
« automatable » mais aucune exploitation active n'est signalée : il passe après.

### Rédaction des faits (anglais)

Les mots viennent des champs du rapport, pas d'une appréciation : `actively exploited`
(SSVC `Exploitation: active`), `automatable`, `known exploited (KEV)`, `ransomware`,
`CVSS x.y`, « N sources ». `automatable RCE` remplace `actively exploited` quand les
deux sont vrais et que le titre annonce une RCE (choix de l'exemple validé).
Quelques formulations du titre sont traduites telles quelles (`erase the logs` →
`logs erasable`, `authentication bypass` → `authentication bypass`…). Un CVSS inconnu
n'est pas inventé : la parenthèse disparaît. En-tête fixe :
`Today: N critical alerts / T. Infra risk:` ; pieds :
`Details: <url>` et `Code: github.com/itsanewborn-GIT/SecDailyBrief`.

### Tenir la limite

Les textes issus du digest sont remesurés à la frontière d'utilisation : X avec son poids
pondéré, Bluesky avec la mesure NFC partagée par le composeur et le client. Les valeurs de
poids déclarées dans le digest ne peuvent pas rendre acceptable un texte hors limite.
Toute erreur de forme ou de mesure invalide les deux blocs du digest : compteurs et
candidats valides sont conservés et les deux textes sont recalculés par les composeurs
historiques ; seule une erreur de champ candidat déclenche la lecture historique.
Les publieurs vérifient également la limite avant le transport ; le refus local de la CLI
précède l'écriture d'une intention `en_cours`.

Une seule liste de variantes, essayées dans cet ordre jusqu'à ce que le texte tienne :
texte complet → sans les mentions CVSS → un élément de moins → un élément de moins et
sans CVSS → … → aucun élément (l'en-tête et les deux liens restent). La variante
appliquée est écrite dans le `.json` et affichée par `apercu`.

- **X** : `poids_x` compte chaque URL (avec ou sans schéma, `github.com/…` compris) pour
  23, les caractères latins pour 1, les autres plages pour 2 (table twitter-text).
- **Bluesky** : `longueur_bluesky` applique une normalisation NFC locale et ignore les
  marques combinantes. Ce n'est pas une implémentation complète de UAX #29 ; les
  séquences combinantes atypiques restent hors garantie et la mesure ne prétend pas
  reproduire celle du PDS. Les textes quotidiens générés sont en anglais en NFC, sans
  emoji (le bandeau des alertes est l'exception). Le plafond local de 300 est vérifié
  avant tout appel réseau.
- **Discord** et **Telegram** : `longueur_utf16` compte les unités UTF-16, mesure
  conservatrice (un caractère hors plan de base compte deux unités). Les plafonds locaux
  sont 2 000 et 4 096 ; les clients les revérifient avant le transport.

### Alertes horaires (`alertes.py`)

Le moteur, en mode `--alerte` (désormais toutes les heures), ajoute à
`<données>/alertes_envoyees.json` les clés de ce qu'il vient d'alerter : lien de
l'article, liens « also covered », et `cve:<id>`. L'état social garde `alertes_vues`
(amorçage au premier passage : les 417 clés existantes sont mémorisées sans aucun post).
Chaque nouveau lot devient un post anglais compact : identifiant KEV/CVE (ou source à
défaut), quatre ou cinq mots-clés du titre, puis un seul lien court vers la page et
l'ancre de la première alerte du lot. S'il ne tient pas, le post annonce « +N more on
the page » et reste sous la limite du réseau :

```text
🚨 New #Cybersecurity alerts
- KEV CVE-2026-107811: nginxui, nginx_ui, known exploited, VulnCheck KEV
- CVE-2026-140457: Missing, Authentication, Critical, Functionality, Hitachi
Details: https://is.gd/abcd
```

Le titre, la source et le score viennent de la ligne `major` que le moteur écrit dans
`journal.log` (retrouvée par CVE). Cette ligne est tronquée à 90 caractères par le
moteur : on ne complète pas la suite ; sans ligne retrouvée, l'alerte reste le CVE seul.
Chaque alerte du lot est mémorisée par réseau dans `alerte-YYYY-MM-DD-<CVE>` ; sur Bluesky, la
clé d'enregistrement est le TID déterministe dérivé de cette chaîne (donc jamais de
doublon avec le post du jour).
Avant l'envoi d'un lot, l'ordre des clés et le texte exact sont mémorisés sous la clé de
tête. Un succès mémorise toutes les clés du lot `publie` dans une seule écriture atomique.
Après une coupure ou une réponse incertaine, Bluesky rejoue le texte mémorisé sous la même
clé ; `getRecord` vérifie qu'il est identique, puis le lot est marqué `publie`. Les alertes
arrivées entre-temps sont publiées dans un lot séparé. X ne renvoie jamais automatiquement
un lot `en_cours`/`incertain` : une vérification manuelle reste nécessaire et ces
métadonnées restent conservées pour elle. Un état antérieur à SOC-05b sans
`cles_lot`/`texte_lot`, ou un lot suspendu dont le texte ne tient plus la limite courante,
n'est pas repris automatiquement : une réconciliation manuelle est requise. Un
enregistrement distant différent reste refusé sans écrasement. Une panne d'écriture après
succès réseau remonte l'erreur et laisse l'état précédent, sans clé du lot marquée `publie`.
Un échec laisse les clés non mémorisées : reprise au passage suivant, sans renvoyer ce
qui est déjà publié. Sans aucun réseau configuré, les clés sont mémorisées sans post
(pas de rattrapage d'alertes périmées plus tard).

## Publier (seulement avec des secrets et une demande explicite)

`publier`, `quotidien` et `alertes` sans `--dry-run` appellent le réseau. Premier post
réel : Bluesky, 19 décembre 2026 à 22:14 UTC (URI ci-dessus), après un `--dry-run` et
un premier `putRecord` refusé (voir la leçon TID ci-dessous) ; X n'a pas de jeton.

| Réseau | Variables d'environnement | Appel |
|---|---|---|
| Bluesky | `SECD_SOCIAL_BLUESKY_IDENTIFIER`, `SECD_SOCIAL_BLUESKY_APP_PASSWORD` | `com.atproto.server.createSession`, `com.atproto.repo.getRecord`, `com.atproto.repo.putRecord` sur `https://bsky.social` |
| X | `SECD_SOCIAL_X_TOKEN` (OAuth 2.0 utilisateur, portée `tweet.write`) | `POST https://api.x.com/2/tweets` |
| Discord | `SECD_SOCIAL_DISCORD_WEBHOOK` (URL officielle du webhook du canal) | `POST https://discord.com/api/webhooks/<id>/<jeton>?wait=true` |
| Telegram | `SECD_SOCIAL_TELEGRAM_TOKEN`, `SECD_SOCIAL_TELEGRAM_CHAT` | `POST https://api.telegram.org/bot<jeton>/sendMessage` |

Le mot de passe Bluesky est un **mot de passe d'application dédié**, jamais le mot de
passe principal. Aucun secret n'est accepté en argument : uniquement par l'environnement.
L'état n'en contient aucun, les messages d'erreur non plus.

Pour les tâches planifiées, les secrets vivent hors dépôt dans
`D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd` (dossier ACL restreint au
compte courant, `icacls /inheritance:r`). Modèle :
[`outils/secrets.exemple.cmd`](outils/secrets.exemple.cmd) ; les deux lanceurs
`outils\tache_quotidienne.cmd` et `outils\tache_alertes.cmd` l'appellent s'il existe.

```powershell
# après avoir posé les variables du réseau voulu dans l'environnement du terminal
python -m secdailybrief_social --date 2026-12-19 publier --reseau bluesky --dry-run
python -m secdailybrief_social --date 2026-12-19 publier --reseau bluesky
python -m secdailybrief_social --date 2026-12-19 publier --reseau discord --dry-run
python -m secdailybrief_social --date 2026-12-19 publier --reseau telegram --dry-run
```

### Idempotence (`state/publications.json`)

Par jour (ou par alerte `alerte-YYYY-MM-DD-<CVE>`) et par réseau, un statut :
`brouillon`, `en_cours`, `publie`, `incertain`, `echec` (un fichier illisible ou un
statut inconnu est refusé, jamais pris pour vide). La racine porte aussi `alertes_vues`.

- `publie` → plus rien n'est envoyé, même si le texte a changé depuis.
- `en_cours` / `incertain` → refus pour X, Discord et Telegram (pas de renvoi aveugle :
  ces API n'offrent pas de clé d'idempotence). Pour Bluesky, la
  reprise est permise parce que le client relit d'abord l'enregistrement du jour :
  même texte → rien n'est réécrit ; autre texte → refus ; absent → `putRecord` avec la
  clé TID déterministe dérivée du jour. Une réponse perdue se rejoue donc sous la même
  clé : jamais de second post.
- **Leçon TID** : le PDS exige que la clé d'un `app.bsky.feed.post` soit un TID (13
  caractères base32-sortables). Notre première clé `secdaily-2026-12-19` a été refusée
  en HTTP 400 `InvalidRequest` (« Invalid TID string format »). `bluesky.rkey(jour)`
  encode désormais les 63 bits de poids fort du SHA-256 du jour en TID valide ; même
  jour → même clé. Test `test_cle_du_jour_est_un_tid_valide_et_deterministe`.
- `echec` (refus 4xx explicite) ou `brouillon` → nouvelle tentative autorisée.
- L'intention `en_cours` est écrite (atomiquement) **avant** l'appel réseau. Un délai
  dépassé, une panne ou un 5xx laissent `incertain` ; une réponse 4xx explicite laisse
  `echec`. Un verrou mono-instance (`.lock`) protège l'état ; le `--dry-run` n'écrit rien.
- **Configuration Telegram partielle** : si une seule des variables
  `SECD_SOCIAL_TELEGRAM_TOKEN` et `SECD_SOCIAL_TELEGRAM_CHAT` est renseignée, `alertes`,
  `quotidien` et `publier --reseau telegram` refusent avant toute écriture d'état. Les
  alertes ne sont pas mémorisées et restent donc publiables après correction ; le message
  nomme la variable réellement absente.

### Page GitHub Pages (`pages.py`)

- Branche `gh-pages` du dépôt public `itsanewborn-GIT/SecDailyBrief` (pas `main` : les commits
  locaux du programme ne sont pas publiés pour autant). Fichiers : `.nojekyll`,
  `social/YYYY-MM-DD.html`, `social/index.html`.
- Clone local dédié : `D:\Security Code GitHub\SecDailyBrief-pages` (clone
  `--single-branch` de `gh-pages`). `pages.publier_page(sortie, jour, clone)` copie la
  page et l'index, commit `Page sociale du YYYY-MM-DD`, puis `git push origin HEAD:gh-pages`.
  « rien de neuf » si le contenu est identique ; échec → message court, sortie 1.
- Avant de publier, le clone fait un `git fetch` de `gh-pages`. Si un passage précédent
  a laissé un commit local après un échec de push, le passage suivant le repousse même
  sans nouveau contenu. Une divergence distante qui empêche le push est signalée en
  erreur ; elle n'est plus masquée par « rien de neuf ».
- Si le clone est seulement en retard, il est avancé par fast-forward avant la copie et
  l'index est recalculé avec les pages distantes, sans perdre leurs liens.
- URL : <https://itsanewborn-git.github.io/SecDailyBrief/social/YYYY-MM-DD.html> ; l'index est
  à `/social/`. Le 19/12 : HTTP 200 vérifié.
- GitHub Pages a été activé sur `SecDailyBrief` (source `gh-pages` /), après le push de
  la branche. La publication des pages ne modifie pas `main` ; la branche `gh-pages` du
  nouveau dépôt public a son propre historique, commencé le 29 décembre 2026.

## Planification (Windows Task Scheduler, heure du poste = Bruxelles)

| Tâche | Quand | Commande |
|---|---|---|
| `SecDailyBrief` (existante, modifiée) | tous les jours à **05:00**, relance toutes les 15 min pendant 2 h | `SecDailyBrief.exe --run --planifie` |
| `SecDailyBrief-Alerte` (existante, modifiée) | **toutes les heures** à :17 | `SecDailyBrief.exe --alerte --planifie` |
| `SecDailyBrief-social-Jour` (nouvelle) | tous les jours à **05:00**, relance toutes les 10 min pendant 2 h | `cmd /c call outils\tache_quotidienne.cmd` → `quotidien` |
| `SecDailyBrief-social-Alerte` (nouvelle) | **toutes les heures** à :30 | `cmd /c call outils\tache_alertes.cmd` → `alertes` |
| `SecDailyBrief-social-Pages` (nouvelle) | **toutes les 5 minutes** | `cmd /c call outils\tache_pages.cmd` → `pages` |

`quotidien` : si le rapport du jour n'existe pas encore (la tâche de 05:00 et celle de
l'application partent ensemble), il le dit et sort 0 ; la relance de 05:10 le prend.
Sans identifiants, il publie seulement la page. Journaux : `state\tache-quotidienne.log`
et `state\tache-alertes.log`. La tâche `SecDailyBrief-social-Pages` n'appelle pas
`env.cmd`, ne poste rien et écrit son journal dans `state\tache-pages.log` ; elle peut
être relancée sans effet si la page et l'index sont déjà à jour. Les tâches tournent sous le compte courant
(`InteractiveToken`), comme celles de l'application.

## Sécurité — fiche de six questions

Détaillée dans [`docs/DECISIONS.md`](docs/DECISIONS.md). En bref :

1. **Réseau** : destinations HTTPS fixes (`https://bsky.social`, uniquement XRPC ;
   `https://api.x.com/2/tweets` ; `https://api.telegram.org`), plus un webhook Discord
   limité à `https://discord.com/api/webhooks/<id>/<jeton>` ; le domaine, le schéma, le
   chemin et l'absence de redirection sont contrôlés. S'y ajoutent `git push` vers
   `origin` (dépôt programme) pour la page. Toute redirection HTTP est refusée.
2. **Secrets** : variables d'environnement seulement ; `Authorization: Bearer` pour
   Bluesky et X, URL de webhook pour Discord et jeton de bot dans le chemin pour
   Telegram. Les secrets ne sont jamais journalisés, jamais dans l'état, et les corps
   d'erreur ne sont jamais recopiés. Le jeton git n'est jamais écrit ni affiché par le
   code ; git utilise le gestionnaire d'identifiants du poste.
3. **Bornes** : réponses lues en flux, plafond 1 Mio (`http_borne.PLAFOND_REPONSE`),
   délai de 30 s contrôlé entre deux blocs ; textes bornés par construction
   (280/300/2 000/4 096 unités selon le réseau) ; titre d'alerte tronqué si besoin.
4. **Validation** : date `YYYY-MM-DD` réelle (aucun chemin dans l'entrée) ; période et
   CVE issues de motifs stricts ; liens affichés seulement en http(s) ; URL de webhook
   Discord et jeton/conversation Telegram validés avant tout appel ; `git push` limité à
   `HEAD:gh-pages` dans le clone `SecDailyBrief-pages` (branche vérifiée).
5. **Persistance** : `state/publications.json` atomique (provisoire, fsync, `os.replace`),
   verrou mono-instance ; fichiers persistés : `state/…`, `site/…`, le clone
   `SecDailyBrief-pages`, et `…\-secrets\env.cmd` (hors dépôt).
6. **Chemins d'échec** : intention notée avant l'appel ; `echec` distinct d'`incertain` ;
   reprise Bluesky idempotente par clé ; X, Discord et Telegram ne renvoient jamais
   après incertitude ; état illisible = refus ; page non poussée → pas de post (le
   `quotidien` sort 1 et sera relancé) ; échec d'alerte → clés non mémorisées.

## Ce qui reste à faire (19 décembre 2026, soir)

- **Secrets Bluesky** : créer/choisir le compte, générer un mot de passe d'application
  et le poser dans `…-secrets\env.cmd` (ou variables d'environnement). Sans cela les
  tâches tournent mais ne postent rien.
- **X** : copier-coller manuel gratuit du texte `site\social\AAAA-MM-JJ.x.txt`, ou
  jeton OAuth 2.0 utilisateur dans `env.cmd` pour l'API payante.
- **Mesures réseau** : taille réelle des réponses XRPC/X et comportement de
  `putRecord`/facettes sur un vrai compte ; le plafond de 1 Mio reste une marge non
  mesurée.
- **Premier essai réel** : `--dry-run`, puis Bluesky seul (le compte n'existe pas encore).

## Structure

```
src/secdailybrief_social/
  lecture.py     rapport texte + stats.db + ssvc_cache → Candidat/Journee
  noms.py        noms courts (règles testées)
  selection.py   regroupement, score, plafond
  redaction.py   faits, textes X/Bluesky/Discord/Telegram en anglais, limites et dégradation
  page.py        page HTML autonome en anglais, assainissement du rapport et CSP + index
  alertes.py     clés d'alerte du moteur, majors du journal, post « 🚨 New #Cybersecurity alerts »
  pages.py       publication vers la branche gh-pages (clone SecDailyBrief-pages)
  etat.py        état d'idempotence par jour/alerte et par réseau (+ alertes_vues)
  verrou.py      verrou mono-instance
  stockage.py    écriture atomique
  http_borne.py  requête HTTPS bornée, redirections refusées
  bluesky.py     client AT Protocol (facettes, putRecord par clé du jour)
  x_api.py       client X API v2 (POST /2/tweets)
  discord_api.py client webhook Discord officiel (POST avec wait=true)
  telegram.py    client Bot API Telegram (POST /sendMessage)
  erreurs.py     RefusDefinitif / IssueIncertaine
  cli.py         apercu · build · pages · publier · alertes · quotidien
outils/
  tache_quotidienne.cmd  tache_alertes.cmd  tache_pages.cmd  secrets.exemple.cmd
   tests/           356 tests, page/CSP testée en navigateur sans sortie réseau
docs/DECISIONS.md fiche de six questions, mesures, choix
exemples/2026-12-19/ sortie anglaise générée le 19 décembre
```

## Tests et lint

La CI installe les verrous hachés et exécute la suite et Ruff sous Ubuntu 22.04 et
Windows Server 2022, avec Python 3.12. Un job Linux distinct exécute Bandit et
OSV-Scanner. Dans un environnement virtuel Python 3.12 activé :

```powershell
python -m pip install --require-hashes -r requirements-build.lock
python -m pip install --require-hashes -r requirements-ci.lock
python -m playwright install chromium
python -m build --no-isolation
python -m pytest -q
python -m ruff check src tests conftest.py
```

Le test `tests/test_page_csp_browser.py` lance Chromium headless sur une vraie page
`page.produire_page()` servie en boucle locale. Il injecte après génération un script inline,
un gestionnaire de clic et une image interdite ; il vérifie les violations CSP, le style inline
et le chargement d'un logo autorisé. Toutes les requêtes du navigateur sont interceptées :
seule la page sur `127.0.0.1` est servie, le logo autorisé reçoit une image SVG locale, et les
autres sorties réseau sont bloquées. Pour exécuter ce test sur Linux, installer aussi les
dépendances système : `python -m playwright install --with-deps chromium`. Le runner fournit
l'OS et des paquets de base ; `--with-deps` installe les paquets manquants via apt. Les logs
CI ont montré 9 paquets installés et 3 mis à jour, avec accès aux dépôts Ubuntu en plus du CDN
Playwright. Le test lui-même ne contacte que la boucle locale.

Playwright est épinglé à `1.66.1` et installe Chromium revision `v1260` (Chrome for Testing
`161.0.8219.4`). La CI installe cette révision sur Windows et Ubuntu 22.04 ; le téléchargement
du navigateur n'a pas d'empreinte SHA-256 indépendante. Ce risque résiduel de chaîne
d'approvisionnement est accepté pour la CI : le runner est éphémère, aucun secret applicatif
n'y est fourni et le jeton du job est limité à `contents: read`, sans droit d'écriture.
Les paquets système Linux viennent de l'image du runner ou des dépôts Ubuntu via apt.

L'extra `dev` épingle aussi `packaging==26.4` et `playwright==1.66.1`.
`tests/test_dependency_policy.py` vérifie les épingles exactes et les empreintes SHA-256 de
toutes les entrées des trois verrous
(`requirements-build.lock`, `requirements-ci.lock` et `requirements-security.lock`). Il refuse
les blocs dupliqués, options d'installation, exigences éditables ou URL, lignes indentées
inattendues, extras et marqueurs d'environnement. Il ne calcule pas la fermeture transitive ni
ne repère une entrée supplémentaire qui reste syntaxiquement valide ;
`pip install --require-hashes` est un contrôle distinct de la CI.

`requirements-build.in` et `requirements-ci.in` sont les sources des verrous. Avec
`pip-tools==7.7.0` et Python 3.12, régénérer chaque verrou depuis la racine du dépôt :

```powershell
python -m piptools compile --quiet --upgrade --resolver=backtracking --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --no-emit-trusted-host --pip-args "--platform win_amd64 --platform manylinux_2_17_x86_64" -o requirements-build.lock requirements-build.in
python -m piptools compile --quiet --upgrade --resolver=backtracking --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --no-emit-trusted-host --pip-args "--platform win_amd64 --platform manylinux_2_17_x86_64" -o requirements-ci.lock requirements-ci.in
```

Le backend PEP 517 est épinglé à `setuptools==84.2.1` dans `pyproject.toml`. PEP 517
n'accepte pas d'empreinte dans `build-system.requires` : la CI installe donc le backend
depuis `requirements-build.lock` avec `--require-hashes`, puis construit avec
`python -m build --no-isolation`. Cette procédure contrôle les entrées du build, sans
promettre des wheels identiques bit à bit entre environnements.

### Analyse de sécurité (SOC-07)

Seuls Bandit `1.9.4` et OSV-Scanner `v2.8.1` sont inclus dans la PR SOC-07. Bandit est
épinglé dans `requirements-security.in`; `requirements-security.lock` contient ses dépendances
avec empreintes. Le job est limité à `contents: read`, désactive les identifiants Git du
checkout et utilise les actions épinglées par SHA dans le workflow. Avec Python 3.12 et
pip-tools `7.7.0`, régénérer ce verrou pour Linux :

```bash
python -m piptools compile --quiet --upgrade --resolver=backtracking --generate-hashes --allow-unsafe --strip-extras --no-emit-index-url --no-emit-trusted-host --pip-args '--platform manylinux_2_34_x86_64 --platform manylinux_2_17_x86_64 --python-version 3.12 --implementation cp --abi cp312' -o requirements-security.lock requirements-security.in
```

Le job Linux exécute `bandit --severity-level low --confidence-level low -r src` ;
aucune règle n'est désactivée globalement. B324 est corrigé par `usedforsecurity=False` :
l'empreinte SHA-1 et l'ancre DOM restent identiques, vérifiées par un test. B101 est remplacé
par un contrôle explicite des identifiants dans le même `try`; un test lance le vrai chemin sous
`python -O` et confirme qu'aucune publication n'est appelée si les identifiants ont disparu.
Les seules suppressions ciblées sont `# nosec B608` sur la requête SQL (la f-string ne construit
que des marqueurs `?`, `cves` sont liés comme paramètres), `# nosec B404` sur l'import
`subprocess`, et `# nosec B603 B607` sur l'appel Git interne. Celui-ci utilise une liste
d'arguments, `shell=False`, et `_environnement_git()` retire les variables `SECD_SOCIAL_*`.
Les quatre justifications sont aussi consignées dans `docs/DECISIONS.md`; aucun `# nosec`
global ni exclusion de règle n'est utilisé.

OSV-Scanner `v2.8.1` est téléchargé depuis la release officielle et vérifié par SHA-256
`57f5f728d1d2e5fe74c38e9e900d3ce707316b206360cfc3a798eb997d183b1f`. Le job transmet tous
les `requirements-*.lock` à OSV via des copies temporaires `.txt` ; aucune exception ni
configuration d'exclusion n'est utilisée. OSV doit accéder à sa base de vulnérabilités ;
si une vulnérabilité est trouvée, le job échoue et aucune exception n'est prévue.

Semgrep est retiré de cette PR. Le verrou du brouillon combiné, conservé localement sur la
branche non poussée `soc-07-semgrep-pending` (`d7c0ade`), contient `mcp==1.29.0` et
`wcmatch==8.5.2`; OSV a trouvé 7 vulnérabilités connues (5 et 2 respectivement). Sans
exception, son job, son verrou et son acquisition des règles restent hors de la PR 2. Les
constats Semgrep `regex_dos` ne sont pas traités dans ce lot. Les tests et Ruff restent sur
Windows et Linux ; Bandit et OSV tournent uniquement sous Linux.

Licence : Apache 2.0 (voir `LICENSE`, `NOTICE`). Dépôts publics depuis le 29 décembre 2026 ;
l'ancien historique reste privé dans l'archive.
