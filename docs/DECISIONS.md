# Décisions et fiche de sécurité — SecDailyBrief-social

État : 19 décembre 2026 (soir). Dépôt local `D:\Security Code GitHub\SecDailyBrief-social`
(branche `main`) et son miroir GitHub privé `Hormerty/SecDailyBrief-social` : `main`
local = `origin/main` = `e01f032`, poussé le 19/12 après élargissement du jeton
(scopes `gist, repo, workflow`), vérifié par API (privé, défaut `main`).
Page publiée sur GitHub Pages du dépôt programme. **Bluesky branché** : mot de passe
d'application dans le fichier de secrets local hors dépôt ; post du 19/12 publié
(`at://did:plc:5tsovykioebirrroeq4q6yb5/app.bsky.feed.post/6xy5vk7w6uawu`) et relu par
l'API publique. Aucun post X. Deux tâches planifiées installées le 19/12.

## Décisions de l'utilisateur du 19 décembre 2026

- **Textes en anglais** sur X et Bluesky, et **page HTML en anglais** (« Rapport
  Bluesky : très beau mais doit être en anglais »). Les messages de la CLI restent en
  français.
- Règle de sélection et pondération **validées** telles quelles.
- **Bluesky d'abord** (compte + mot de passe d'application, `--dry-run` puis réel) ;
  X en copier-coller manuel gratuit ou API payante (jeton).
- **Création** : tâche quotidienne à **05:00 (heure belge) tous les jours** + envois
  d'**alertes toutes les heures** si nouvelles failles trouvées durant la journée ;
  **hébergement de la page sur GitHub**.
- En-tête fixe traduit : `Today: N critical alerts / T. Infra risk:`.

## La fiche de six questions (`RELEASE.md`, « A new surface is reviewed before the commit »)

### 1. Réseau

| Client | Destination (fixe) | Méthode | Données envoyées |
|---|---|---|---|
| `bluesky.py` | `https://bsky.social/xrpc/com.atproto.server.createSession` | POST | identifiant + mot de passe d'application (corps JSON) |
| `bluesky.py` | `https://bsky.social/xrpc/com.atproto.repo.getRecord?…` | GET | `repo`, `collection`, `rkey` dans la requête ; `Authorization: Bearer` |
| `bluesky.py` | `https://bsky.social/xrpc/com.atproto.repo.putRecord` | POST | enregistrement `app.bsky.feed.post` (texte, langue `fr`, facettes, date) ; `Authorization: Bearer` |
| `x_api.py` | `https://api.x.com/2/tweets` | POST | `{"text": …}` ; `Authorization: Bearer` |
| `pages.py` | `git push origin HEAD:gh-pages` | — | page HTML publique vers le dépôt programme (clone `SecDailyBrief-pages`) |

- Les destinations API sont des **constantes** ; aucune URL de base ne vient de
  l'environnement ou de la ligne de commande. HTTPS obligatoire.
- **Redirections** : `http_borne._SansRedirection` lève `RedirectionRefusee` pour
  301/302/303/307/308. Aucun `Authorization` ne part vers une autre origine.
- `pages.publier_page` vérifie que le clone est sur la branche `gh-pages` et pousse
  seulement `HEAD:gh-pages` (jamais `main`, jamais `--force`). Le jeton git n'est jamais
  lu ni écrit par le code : git utilise le gestionnaire d'identifiants du poste.
- Pas de résolution DNS manuelle ni d'épinglage d'adresse : la destination est un nom
  fixe du fournisseur, pas une URL fournie par un flux ou un utilisateur.
- **Nouveau avec les alertes** : lecture seule de `alertes_envoyees.json` et
  `journal.log` dans le dossier de données (aucun réseau).

### 2. Secrets

- Variables d'environnement uniquement :
  `SECD_SOCIAL_BLUESKY_IDENTIFIER`, `SECD_SOCIAL_BLUESKY_APP_PASSWORD`,
  `SECD_SOCIAL_X_TOKEN`. Rien sur la ligne de commande, rien dans un fichier suivi,
  rien dans l'état.
- Pour les tâches planifiées : `D:\Security Code GitHub\SecDailyBrief-social-secrets\env.cmd`
  (hors dépôt, dossier créé avec `icacls /inheritance:r` puis seul le compte courant
  a accès). Modèle vide `outils/secrets.exemple.cmd`. Les lanceurs `.cmd` l'appellent
  s'il existe.
- En-tête unique : `Authorization: Bearer <jeton de session Bluesky ou jeton OAuth X>`.
  Le mot de passe d'application ne part que dans le corps de `createSession`, vers
  `https://bsky.social` uniquement.
- Les messages d'erreur ne recopient jamais le corps d'une réponse HTTP : seulement le
  statut et un code court (`InvalidToken`, `RecordNotFound`…). Testé : ni le mot de passe,
  ni le JWT n'apparaissent dans une erreur ou dans l'état.
- Aucune journalisation du corps de requête. La CLI n'affiche que le texte public.
  Les logs des tâches (`state\tache-*.log`) ne contiennent que la sortie de la CLI.

### 3. Bornes

| Borne | Valeur | Justification |
|---|---|---|
| `http_borne.PLAFOND_REPONSE` | 1 Mio (`1 << 20`) | réponse XRPC `createSession`/`putRecord` de quelques Ko d'après le protocole ; marge très large. **Pas encore mesuré sur le réseau.** Un test plancher vérifie qu'un octet de plus que le plafond est refusé. |
| `http_borne.DELAI_S` | 30 s | délai par opération de socket et entre deux blocs de lecture (`time.monotonic`) ; total vérifié à chaque bloc. Testé avec une horloge simulée. |
| Limite X | 280 pondérés | règle X ; URL (même nue) = 23 ; poids par plage twitter-text. Texte du 19/12 : **253**. |
| Limite Bluesky | 300 | mesure NFC locale `redaction.longueur_bluesky` (sans marques combinantes), avant tout appel (`ValueError` si le texte dépasse). Ce n'est pas une implémentation complète de UAX #29, les séquences atypiques sont hors garantie et le comptage du PDS n'est pas reproduit. Texte du 19/12 : **295**. |
| Nombre de faits par post | 3 produits | plafond de lisibilité ; dépassé seulement par dégradation explicite (variante). |
| Post d'alerte | 1 à plusieurs CVE d'un lot | identifiant KEV/CVE + quatre ou cinq mots-clés factuels par ligne ; lien court unique vers la page et l'ancre de la première alerte ; `+N more on the page` pour le surplus ; variante notée. |
| `pages.py` timeouts | 120 s par commande git | clone local déjà présent ; push d'un petit fichier. |

Lecture en flux : `_lire_borne` lit par blocs de 64 Kio, s'arrête à `plafond + 1`
octets et lève `ReponseTropGrande`. Les corps d'erreur HTTP sont lus avec le même
plafond et jamais recopiés.

### 4. Validation

- **Date** : `lecture.valider_date` exige `^\d{4}-\d{2}-\d{2}$` puis
  `datetime.date.fromisoformat`. Un chemin (`../…`) ou une date impossible est refusé
  avant toute construction de chemin. Le fichier lu est
  `<données>/archive/<date>.txt` seulement.
- **Rapport** : un en-tête sans les quatre compteurs lève `JourneeIllisible` → sortie 2,
  aucun post. Un titre qui se termine par `[Beta]` n'est pas pris pour des métriques.
- **Digest de partage** : les deux blocs X et Bluesky sont validés ensemble avant usage :
  types stricts, six champs requis et bornes des métadonnées ; les textes sont mesurés par
  les fonctions réseau et doivent tenir dans leurs limites. Une anomalie dans l'un des blocs
  écarte tous les textes du digest et reprend le calcul historique pour les deux réseaux.
  Les métadonnées de poids déclarées ne font pas autorité : la composition porte la mesure
  réelle et la limite constante du réseau. Les champs chaîne des candidats du digest (titre,
  nom, produit, lien, CVE et TTP) sont aussi vérifiés pour l'encodage UTF-8 ; un surrogate
  isolé invalide le digest et déclenche la lecture historique. Les scores CVSS/EPSS doivent
  être finis et convertibles en `float` ; NaN, les infinis et les entiers trop grands
  invalident aussi le digest. Un candidat invalide fait rejeter tout le digest et relire le
  rapport historique. Un bloc de texte invalide, lui, ne rejette que les deux textes du
  digest : compteurs et candidats valides sont conservés, et les composeurs historiques
  recalculent les deux textes à partir de ces données. Seule la finitude est garantie : les
  bornes de vraisemblance (CVSS 0–10, EPSS 0–1) ne sont pas contrôlées. La même vérification
  de finitude est appliquée aux scores de `stats.db` et du rapport historique ; un score
  booléen, non fini ou débordant est ignoré comme absent, sans changer le repli.
- **CVE** : motif strict `CVE-[0-9]{4}-[0-9]{4,}` (chiffres ASCII) ; lien NVD construit avec
  `urllib.parse.quote`.
- **URL** : une URL n'est rendue cliquable que si elle commence par `https://` ou
  `http://` ; `javascript:` reste du texte échappé. Tout titre, nom ou métrique est
  échappé (`html.escape(quote=True)`).
- **Alertes** : les clés lues dans `alertes_envoyees.json` ne sont acceptées comme
  articles que pour les `cve:` dont l'identifiant complet valide le motif strict (32 caractères
  au plus) ; la clé est canonicalisée avant mémorisation ; le titre
  est une ligne du journal local du moteur, échappé à l'affichage ; les clés `http`
  ne servent qu'à retrouver un lien contenant le CVE.
- **État** : `etat.charger` valide version, structure et statut dans `ETATS` ; tout le
  reste est `EtatIllisible` (refus, jamais un état vide). `alertes_vues` doit être une
  liste pour être utilisée ; sinon le passage fait un amorçage.

### 5. Persistance

| Fichier | Quand | Écriture |
|---|---|---|
| `state/publications.json` | `publier`, `alertes`, `quotidien` sans `--dry-run` | `stockage.ecrire_atomique` : provisoire dans le même dossier, `fsync`, `os.replace` |
| `state/publications.json.lock` | idem | verrou système `msvcrt.locking` / `flock`, relâché en fin de bloc |
| `site/social/*.html`, `*.txt`, `*.json`, `index.html` | `build` / `quotidien` | atomique |
| `state/tache-quotidienne.log`, `state/tache-alertes.log` | lanceurs `.cmd` | ajout par `>>` (hors dépôt, ignoré par git) |
| `D:\Security Code GitHub\SecDailyBrief-pages\social\…` | `quotidien` | copie puis commit et push `gh-pages` |
| `…\SecDailyBrief-social-secrets\env.cmd` | créé par l'utilisateur | hors dépôt, ACL restreinte |

- L'état est relu après verrou ; les clés sont (jour|`alerte-jour-CVE`, réseau) ;
  `maj` est horodaté en UTC. La racine porte `alertes_vues` (liste des clés d'alerte
  déjà traitées : 417 à l'amorçage du 19/12, soit l'existant sans aucun post).
- Aucun `--dry-run` n'écrit : ni état, ni verrou, ni dossier, ni page poussée (testé).

### 6. Chemins d'échec

- **Avant l'appel** : décision d'état puis présence des secrets ; un secret manquant
  sort sans toucher l'état. Sans aucun réseau configuré, `quotidien` écrit la page et
  s'arrête ; `alertes` mémorise les clés sans poster (pas de rattrapage futur).
- **Longueur locale** : les textes X et Bluesky sont remesurés avant toute intention
  `en_cours` ; un dépassement est un refus local certain, sans écriture d'état ni appel
  réseau. Les clients gardent aussi leur propre garde-fou avant transport.
- **Intention d'abord** : `statut: en_cours` + empreinte SHA-256 du texte + variante
  enregistrés avant l'appel réseau.
- **Refus définitif** (4xx, réponse sans identifiant, panne réseau avant l'écriture)
  → `statut: echec` ; nouvelle tentative autorisée.
- **Issue incertaine** (délai, connexion coupée, 5xx, réponse illisible après envoi)
  → `statut: incertain`. X ne renvoie **jamais** automatiquement dans cet état.
- **Bluesky** : `putRecord` sous la clé `secdaily-<clé>`, précédé d'un `getRecord`.
  Enregistrement absent → écriture ; même texte → `deja_presente=True` ; autre texte →
  `RefusDefinitif`, pas d'écrasement. Une reprise après réponse perdue retombe sur la
  même clé.
- **Alertes** : si une publication échoue ou reste incertaine, `alertes_vues` n'est pas
  étendu : reprise au passage suivant ; les posts déjà publiés sont sautés par l'état.
  Avant l'envoi d'un lot, la clé de tête mémorise l'ordre des clés (`cles_lot`) et le texte
  exact (`texte_lot`). Un succès note toutes les clés `publie` dans une seule écriture
  atomique puis retire ces métadonnées. Après une coupure ou une réponse incertaine,
  Bluesky rejoue le texte mémorisé sous la même clé, `getRecord` vérifie l'identité, puis
  les clés du lot passent `publie` ; les alertes arrivées entre-temps forment un lot séparé.
  X ne renvoie jamais automatiquement un lot `en_cours`/`incertain` ; une vérification
  manuelle reste nécessaire et les métadonnées X restent conservées pour elle. Un état
  antérieur à SOC-05b sans `cles_lot`/`texte_lot`, ou un lot suspendu dont le texte dépasse
  la limite courante, n'est pas repris automatiquement : réconciliation manuelle requise.
  Un enregistrement distant différent sous la même clé reste refusé (`RefusDefinitif`) sans
  écrasement. Une panne d'écriture après succès réseau remonte l'erreur et laisse l'état
  précédent. Un succès complet étend `alertes_vues` à la liste courante du moteur.
- **Page** : si le clone gh-pages manque / mauvaise branche / commit ou push échoue →
  `ErreurPages`, sortie 1, **pas de post** (le lien ne doit pas mener à une 404).
  Le rapport du jour absent n'est pas une erreur : sortie 0, la relance de 10 min prend.
- **État corrompu** → `EtatIllisible`, sortie 2, aucun appel réseau.
- **Deux instances** → `VerrouIndisponible`, sortie 2, rien n'est fait.

## Mesures et vérifications faites le 19 décembre 2026

- Rapport réel lu : `D:\SecDailyBrief-data\archive\2026-12-19.txt` — 412 items,
  critiques 92, importants 151, 205 CVE. Cinq priorités dans le rapport.
- Texte X anglais : **253 / 280 pondérés**, variante « complet » ; texte Bluesky :
  **295 / 300 caractères**, variante « 3/3 éléments, sans CVSS ».
- Page générée : `site/social/2026-12-19.html` (7896 octets ; 7863 servis par GitHub,
  fins de ligne normalisées), résumé `.json` 2357 octets. Rendu contrôlé dans Edge en
  tête (capture locale) avant la traduction ; la version anglaise en est la traduction
  stricte (mêmes données).
- **Page publiée et vérifiée** : `https://hormerty.github.io/SecDailyBrief/social/2026-12-19.html`
  → HTTP 200, `lang="en"`, titre « Cybersecurity watch, 19 December 2026 », 7863 octets ;
  `…/social/` → 200, index anglais. Branche `gh-pages` de `Hormerty/SecDailyBrief` ;
  GitHub Pages activé (source `gh-pages` `/`, statut `built`).
- **Alertes** : amorçage testé sur les vraies données → 417 clés mémorisées, aucun
  post. Le journal du 19/12 contient deux exemples réels de lignes `major`
  (`CVE-2026-155716` HPE iLO, GitHub Advisory, score 14 ; `CVE-2026-107811` nginxui,
  VulnCheck KEV, score 14) utilisés dans les fixtures.
- **Tâches planifiées** (heure du poste = Bruxelles, vérifié) :
  `SecDailyBrief` 05:00 tous les jours + PT15M × 2 h ; `SecDailyBrief-Alerte` PT1H
  (prochaine 19:17) ; `SecDailyBrief-social-Jour` 05:00 + PT10M × 2 h (prochaine le
  20/12 05:00) ; `SecDailyBrief-social-Alerte` PT1H à :30 (prochaine 19/12 19:30).
  Les deux lanceurs `.cmd` ont été exécutés à la main : sorties 0, logs écrits,
  état d'amorçage créé.
- Suite : **148 tests passés** ; `ruff check` propre.
- **Non mesuré** : taille réelle des réponses XRPC/X (aucun appel réseau social n'a été
  fait : aucun secret). Le plafond de 1 Mio est une marge à confirmer au premier essai.
- **Dépôt privé poussé** : `git push -u origin main` a réussi le 19/12 après que
  l'utilisateur a élargi le jeton ; `refs/heads/main` distant = `e01f032a4418`, API :
  `private: true`, `default_branch: main`, racine = 13 entrées (`src`, `tests`, `docs`,
  `outils`, `exemples`…), auteur noreply GitHub.
- **Premier post réel** : Bluesky, 19/12/2026 (URI ci-dessus) via
  `publier --reseau bluesky` après `--dry-run`. Un premier `putRecord` a été refusé en
  HTTP 400 `InvalidRequest` : **la clé d'un `app.bsky.feed.post` doit être un TID** (13
  caractères base32-sortables, bit de poids fort 0) — `secdaily-YYYY-MM-DD` ne l'était
  pas. `bluesky.rkey()` encode désormais les 63 bits de poids fort du SHA-256 de la clé
  du jour en TID déterministe ; retrouver le post se fait par cette clé. Aucun post X,
  aucun jeton X.

## Choix de rédaction (anglais)

- En-tête fixe : `Today: N critical alerts / T. Infra risk:` ; pieds `Details: <url>`
  et `Code: github.com/Hormerty/SecDailyBrief`.
- `actively exploited` (SSVC `Exploitation: active`), `automatable RCE` remplace
  `actively exploited` quand SSVC dit les deux et que le titre annonce une RCE ;
  sinon `automatable` seul. `known exploited (KEV)` seul ; KEV omis si déjà
  `actively exploited` (choix de l'exemple validé).
- `logs erasable` vient du titre source « attackers can erase the logs ».
- Alertes (24 décembre, modèle X de l'utilisateur) : bandeau
  `🚨 New #Cybersecurity alerts`, puis jusqu'à ce qui tient sous la limite du réseau en
  lignes `- KEV CVE-…: mots-clés, known exploited, source, score` ; `+N more on the
  page` pour le surplus et `Details:` vers la page du jour avec ancre, pas vers
  l'article. Le texte source garde `https://` ; X peut masquer le schéma à l'affichage.
- Les CVE affichées sur la page sont celles que le rapport texte cite pour la ligne.

## Points laissés à l'utilisateur

1. **Secrets Bluesky** : compte + mot de passe d'application dans `env.cmd` (ou variables
   d'environnement) ; le compte n'existe pas encore.
2. **X** : manuel (`.x.txt`) ou jeton OAuth 2.0 utilisateur dans `env.cmd`.
3. **Accès du jeton GitHub** au dépôt `Hormerty/SecDailyBrief-social` pour y pousser `main`.
4. Premier essai réel encadré (Bluesky seul), puis mesures de réponse pour le plafond.

## Partage depuis le mail (19 décembre 2026, soir) — source unique

L'utilisateur a d'abord retenu **X, Bluesky et Telegram** (Discord abandonné pour
l'instant). **Mise à jour du 29 décembre 2026 : le partage comporte quatre logos
cliquables, X, Bluesky, Telegram et Discord.** Les liens figurent dans le
**HTML du mail**, la **version texte** et le **PDF** ; présentation
« Partager sur » suivi des **vrais logos hébergés sur GitHub Pages** (pas de badge texte) ;
et la **source unique** du message.

- **Moteur** (`Sec_Daily_report-`, PR #65, fusion `ca024659f5d6ac8c23680fc1ec35db9d246b5409`,
  ré-épinglé dans `vendor/veille.py` 372 616 octets) : `construire_partage(groups, …)`
  calcule la sélection, les faits et les textes X/Bluesky (port des règles validées) ;
  `partage.json` est écrit dans le dossier de données avant l'envoi ; `render_html`
  ajoute le pied « Partager sur » + les quatre logos cliquables ; `render_text` ajoute
  les quatre liens en clair (le PDF les rend cliquables via `_ligne_en_xml`).
  `liens_partage()` construit les URL d'intention : `x.com/intent/tweet?text=…`,
  `bsky.app/intent/compose?text=…`, `t.me/share/url?url=<page>&text=…` (le texte
  Telegram est celui de X moins la ligne `Details:` que `url` fournit déjà), et
  `discord.com/app` (pas de web intent prérempli : le message est collé).
- **Logos** : `x.png`, `bluesky.png`, `telegram.png`, `discord.png` sur `gh-pages`
  (`social/logos/`), vignettes PNG issues de Wikimedia Commons et de l'archive
  officielle Discord — voir `docs/LOGOS.md`. URL vérifiées 200.
- **Dépôt social** : `lecture.charger_journee` lit `partage.json` en priorité (date du
  jour, forme contrôlée), construit `Journee` depuis `priorites`/`retenus` et met les
  textes du moteur dans `Journee.textes` ; `cli._compositions` les utilise tels quels.
  Repli sur la lecture historique (archive + stats.db + ssvc) si le digest est absent,
  d'un autre jour ou incomplet. Tests `tests/test_digest.py` (fixture
  `tests/fixtures/partage-2026-12-19.json` produite par le moteur) : le texte vient
  bien du digest (le modifier change la sortie), et le repli rend le même exemple validé.
- **Cadence** : `alerte.yml` du moteur passe à `17 * * * *` (toutes les heures) ;
  côté application, `heures_alerte` (1..24, défaut 1, proposé 1,2,3,4,6,8,12) dans
  l'onglet Planification pilote le XML de la tâche (`PT{N}H`) et le timer Linux.
- **Vérifié** : moteur 333 tests / 2 sautés + 12 nouveaux tests de partage ; application
  **738 passés / 24 sautés** ; social **148 tests** + ruff ; logos 200.

## Page du jour : rapport complet sous la page compacte (20 décembre 2026)

Méthode 1 retenue par l'utilisateur : la page compacte (cartes, méthode, balises OG)
reste, et le corps du rapport HTML du mail (`archive/<jour>.html`, `<body>`) est déroulé
dessous à la même URL. `page.corps_du_rapport()` extrait le body ; `_build` lit l'archive
du jour et `page.produire_page(journee, url, rapport_html)` l'insère dans
`<section id="rapport-complet">`. Grandeurs : 19/12 178 308 octets (contre 7 896),
20/12 76 896 (contre 7 319) — très loin des limites GitHub Pages. Pages 19 et 20
republiées sur `gh-pages` et vérifiées HTTP 200. Les titres « CVE-…: ? ? » du rapport
archivé (produit avant le correctif moteur) sont corrigés à l'affichage par
`page.corriger_titres_du_rapport` (nom du digest s'il existe, sinon le CVE seul) ;
l'archive sur disque n'est pas touchée. Tests : **148**, ruff. Commits sociaux `f1b1412`
et `277dc8a`.

## Résumés cohérents dans la page HTML (23 décembre 2026, ~16 h)

L'utilisateur a signalé que le rapport HTML public contenait des entrées sans explication
(liste d'avis orange de GitHub, entrée VulnCheck sans description) et d'autres beaucoup trop
longues (OpenEMR : 1 404 caractères dans le relevé du matin), avec un titre d'ancre sur la
carte d'alerte CVE-2026-144413. Règle retenue : **un résumé court, borné et de même taille
pour tous les niveaux**, au lieu du seul détail des scores critiques.

- Moteur : `_resume_public` normalise les espaces et retire le bruit ; `_tronquer_resume`
  borne à **240 caractères** en préférant une fin de phrase des quatre cinquièmes du budget ou, sinon,
  une frontière de mot suivie de `…`. Un détail vide, identique au titre ou déjà contenu dans
  le titre n'est pas répété. Les priorités du jour et toutes les rubriques utilisent le même
  appel. VulnCheck garde sa provenance (date d'ajout KEV, statut CISA, canaries/rançon) ;
  lorsque celle-ci est tout ce qu'il fournit, le résumé dit explicitement que la source n'a
  pas fourni de description. GitHub Advisory utilise désormais sa `description` (bornée à
  1600 caractères au stockage) au lieu du seul `summary` que l'API tronque vers 120
  caractères. Les alertes livrées stockent leur `resume` dans `alertes_publiees.json`
  (champ optionnel, historique v1 toujours lisible).
- Social : `AlertePubliee.resume` est validé et borné à 240 caractères, puis rendu échappé
  dans une classe `.resume-alerte` entre les métadonnées et les CVE. Un historique antérieur
  sans `resume` reste accepté. Les filtres de sécurité existants (HTML échappé, liens
  http(s), tri par heure, plafonds) ne changent pas.

## Assainissement du rapport HTML et CSP (27 décembre 2026)

Le premier audit statique du social avait signalé SOC-01 : `page.produire_page()` insérait
le corps HTML archivé sans échappement. Un débat contradictoire sur le snapshot complet a
établi que le sink acceptait effectivement du HTML brut, mais qu'aucune chaîne tierce non
échappée n'était démontrée : `render_html()` du moteur échappe ses champs et ne crée de
lien que pour http(s). Le risque restait donc un sink non défensif, et non une vulnérabilité
exploitable établie. Le durcissement a été décidé comme défense en profondeur.

- `page.assainir_rapport_html()` passe le fragment à `nh3==0.3.8` (Ammonia, analyse HTML et
  CSS en Rust), au moment exact de l'insertion dans `produire_page()`. Le balisage et les noms
  de propriétés CSS sont analysés par nh3, jamais par une regex. Après cette analyse,
  `_BACKGROUND_HEX` ne fait qu'une réécriture de format pour le raccourci couleur hexadécimal
  et la liste exacte `LOGOS_PARTAGE` borne les images ; `background` n'est pas une propriété
  admise en elle-même. Les schémas actifs sont limités à http(s) ; les liens relatifs du
  rapport (`index.html`, `../rapport.html`, jour voisin) restent conservés.
- Balises autorisées : `a b br div h1 h2 h3 img li ol p small span strong ul`. Attributs
  limités par balise : `href`, `style`, `title`, `target`, `id`, `role`, `src`, `alt`,
  `width`, `height`. `rel` est imposé par nh3 à `noopener noreferrer` ; `target` seulement
  `_blank`, `role` seulement `note`, `src` d'image seulement une des huit URL exactes de
  `LOGOS_PARTAGE`.
- Les propriétés CSS utiles au rapport sont filtrées par nh3 (bordures, couleurs, marges,
  tailles, alignements, etc.). Le raccourci couleur `background:#rrggbb` du moteur est
  réécrit en `background-color` ; toute valeur `background:url(...)`, `position`, etc. est
  retirée. `script`, `style`, `iframe`, `object`, `embed`, `svg`, `math`, formulaire, `meta`
  et `base` ne font pas partie des balises admises.
- Images : quatre noms exacts — `x`, `bluesky`, `telegram`, `discord` — sur l'origine
  `itsanewborn-git.github.io` et l'ancienne `hormerty.github.io`. Le tuple `LOGOS_PARTAGE`
  est l'unique source des huit URL pour le filtre et pour la CSP. Les rapports antérieurs au
  changement de compte utilisent encore l'ancienne origine.
- Les trois générateurs (`produire_page`, `produire_page_alertes`, `produire_index`) portent
  une CSP : `default-src 'none'; script-src 'none'; object-src 'none';
  style-src 'unsafe-inline'; img-src <huit URL exactes de LOGOS_PARTAGE>; base-uri 'none';
  form-action 'none'`. Les styles en ligne sont nécessaires à la page et au rapport ; les
  scripts et formulaires sont interdits, les images limitées aux logos. Une meta CSP ne
  couvre pas `frame-ancestors`, qui n'est donc pas promise ici.
- Dépendance d'exécution `nh3==0.3.8` épinglée dans `pyproject.toml` et dans
  `requirements-ci.lock` avec les empreintes des roues Linux x86_64 et Windows amd64.
- Tests : rapport hostile (scripts, iframe, base, gestionnaires `on*`, javascript:, image
  distante, target `_top`, style `background:url`) assaini sans perte du rapport légitime
  (styles, fond couleur, liens http(s), logos actuels et historiques) ; CSP sur les trois
  pages et résistance à un faux meta CSP dans le rapport. Un test vérifie qu'un PNG non
  publié sous le répertoire des logos est rejeté. Les sept rapports réels archivés du 21 au
  27 décembre ont fait l'objet d'une vérification manuelle ponctuelle hors suite automatisée :
  texte, balises, liens, logos et styles étaient conservés après passage.
  Suite : **173** tests, Ruff propre.

## SOC-02 — environnement Git sans secrets de publication (27 décembre 2026)

Le test aveugle gratuit (Nemotron 3.5 Lightning) avait surqualifié SOC-02 en
`vulnerability_candidate` majeure et ajouté un constat invalide sur `.git/config`. Le second
avis payant Claude Haiku 5.5 (417 336 tokens d'entrée, 14 138 de sortie, 0,0488 $ estimé) a
correctement établi qu'aucune capacité nouvelle n'est démontrée : un acteur qui peut écrire un
hook ou la configuration locale du clone `gh-pages` lit déjà `env.cmd` en clair.

Le fait de moindre privilège est réel : `pages.publier_page()` lance Git via
`subprocess.run` sans `env=`, donc Git et ses hooks héritent des variables chargées par les
scripts de tâche, dont `SECD_SOCIAL_BLUESKY_APP_PASSWORD` et `SECD_SOCIAL_X_TOKEN`.
`pages._environnement_git()` copie désormais l'environnement en retirant toute variable dont
le nom commence par `SECD_SOCIAL_` (comparaison sans tenir compte de la casse). Le reste
de l'environnement est conservé pour le gestionnaire d'identifiants Git et le système.

Le test `test_les_hooks_git_ne_voient_pas_les_secrets_de_publication` installe un vrai hook
`pre-commit` temporaire qui recopie l'environnement reçu. Il voit aujourd'hui le témoin
`SECD_TEST_HOOK`, mais ni les trois variables `SECD_SOCIAL_*`, ni les sentinelles de mot de
passe ou de jeton. Il échouait avant ce correctif. Suite sociale : **173** tests, Ruff propre.

## SOC-03 — validation stricte des clés CVE (27 décembre 2026)

Le constat initial était un durcissement d'intégrité : `alertes.construire_alertes()` prenait
toute chaîne `cve:` et en retirait les espaces extérieurs, sans vérifier que le reste était
un identifiant CVE. Une clé telle que `cve:CVE-2026-0001\n- Fausse alerte officielle` créait
donc une alerte dont le champ `cve` contenait un saut de ligne, que le résumé de post pouvait
recopier. La précondition était une écriture ou corruption locale de `alertes_envoyees.json` ;
aucune influence par un flux tiers n'est démontrée. C'est une validation d'entrée, pas une
vulnérabilité distante confirmée.

`alertes._cve_de_cle()` exige maintenant `CVE-YYYY-NNNN…` en correspondance complète et
32 caractères au plus, chiffres ASCII uniquement. `lire_cles()` écarte les clés `cve:`
invalides et canonicalise les clés valides (espaces extérieurs retirés) avant qu'elles
n'entrent dans l'état `alertes_vues` ; `construire_alertes()` applique la même validation
pour tout appel direct. Le repli sans CVE exige maintenant une clé http(s) et valide aussi le
CVE éventuellement extrait du journal.
Le fichier réel du 27 décembre contenait 358 clés CVE valides sur 358, longueur maximale 19 ;
le plafond de 32 ne rejette aucun cas réel. Les tests couvrent la borne exacte 32/33.
Deux tests rouges avant correctif, verts après : injection avec saut de ligne, format
invalide, longueur excessive, déduplication et absence de repli indu. Suite sociale :
**173** tests, Ruff propre.

## SOC-04 — validation des textes de partage et mesure réseau (28 décembre 2026)

`lecture._candidat_du_digest` vérifie que les champs chaîne des candidats peuvent être
encodés en UTF-8 ; un surrogate isolé fait rejeter la journée digest et la lecture revient
au rapport historique. `cli._compositions` valide ensuite les six champs de chacun des
blocs X et Bluesky avant de retenir les textes. Les entiers sont stricts (un booléen ne
vaut pas entier), les métadonnées restent dans les bornes du réseau et `nb_elements` ne
dépasse pas le nombre de candidats retenus.
La mesure réelle du texte est autoritaire : un bloc invalide ou un texte au-delà de sa
limite écarte les textes du digest des deux réseaux et utilise les composeurs historiques.
Les textes valides du moteur restent inchangés ; `Composition.poids` et `Composition.limite`
portent la mesure et la constante réseau.

Bluesky emploie la même mesure NFC locale sans marques combinantes dans le composeur et le
client ; un texte accepté par le premier n'est donc pas refusé par le second avant réseau.
Cette mesure n'implémente pas complètement UAX #29 : les séquences combinantes atypiques
restent hors garantie et elle ne prétend pas reproduire le comptage du PDS. La CLI vérifie
la longueur après les retours d'idempotence/refus de `etat_mod.decider`, mais avant toute
intention `en_cours`, et `x_api.publier` garde une défense en profondeur avant le transport.
Les gardes de reprise et de panne réseau restent inchangées.

Les tests ciblés initiaux échouaient avant correctif : **16 failed, 40 passed** sur les
quatre modules concernés. Après correctif : **67 passed** ciblés, puis **228 passed** sur la
suite complète (`79.79 s`). Lors du complément de revue, les tests de régression ajoutés ont
reproduit **8 échecs et 71 réussites** avant le complément de code ; ils passent ensuite avec
**79 passed**. Le complément final de revue a reproduit le cas d'un nom de candidat
surrogate (`1 failed` avant correction), puis le repli historique a passé le test sans
erreur d'encodage. Les tests de mesure réseau ont été déplacés dans `test_redaction.py`
sans changer le nombre de cas. Le dernier complément a reproduit huit échecs sur NaN,
infinis et entiers hors conversion `float`; après rejet des scores non finis ou débordants,
les tests digest ciblés passent (**61 passed**). Les candidats invalides ont maintenant des
cas paramétrés sur les six champs chaîne, dans `priorites` et `retenus`; le test de bloc de
texte invalide vérifie aussi la conservation des données du digest. Le complément suivant
a reproduit trois échecs sur les scores de `stats.db` et le CVSS historique hors conversion ;
après filtrage des scores non finis, les trois cas ciblés passent. Un dernier correctif a
reproduit l'OverflowError d'un EPSS historique de 400 chiffres, l'a interceptée, retiré les
gardes de type redondantes du digest et ajouté les cas booléen/chaîne correspondants. Un
ultime complément a couvert la branche ValueError d'un EPSS de plus de 4300 chiffres, borné
la conversion des sources et transformé un compteur d'en-tête illisible en
JourneeIllisible. Le total est désormais **282 tests**. La suite complète a donné
**282 passed** (`78.56 s`, Chromium inclus), Ruff `0.17.6` est propre, la politique des
dépendances donne **26 passed** et le build `1.6.1` via `python -m build --no-isolation`
réussit avec l'avertissement `project.license` déjà prévu pour un lot séparé. La suite
complète avait d'abord révélé l'absence locale du navigateur Playwright ; après installation
du Chromium associé à Playwright `1.66.1` sous `D:\`, elle est passée. Aucun moteur,
application principale, dépendance ni version du projet n'a été modifié.

## SOC-05 — mémorisation atomique d'un lot d'alertes (29 décembre 2026)

L'audit interne du 28 décembre 2026 a confirmé un défaut de robustesse `minor` : un lot
d'alertes part en un seul message, mais l'état était écrit en deux temps. Une coupure entre
les deux laissait la clé de tête `publie` et les suivantes non mémorisées ; au passage
suivant, X renvoyait les alertes restantes et Bluesky écrivait sous une nouvelle clé (nouveau
`rkey`).

Le succès réseau de `_executer_publication` reçoit maintenant les autres clés du lot
(`autres_cles`) et mémorise toutes les clés `publie` avec les mêmes champs avant un unique
`enregistrer`. La boucle d'alertes ne fait plus de seconde écriture. Une coupure avant cette
écriture laisse la clé de tête `en_cours`/`incertain` et aucune clé `publie` ; X ne renvoie
pas automatiquement, Bluesky reprend sous la même clé après `getRecord` et comparaison du
texte.

Trois tests ajoutés échouent sur `e5ffeca` (**3 failed**) puis passent : succès X écrit les
deux clés ensemble, coupure X avant l'écriture du lot sans renvoi, coupure Bluesky avant
l'écriture du lot avec reprise sous la même clé. Suite complète : **285 passed**
(`84.24 s`, Chromium inclus) ; Ruff propre ; politique des dépendances **26 passed** ; build
via `python -m build --no-isolation` réussi avec l'avertissement `project.license` déjà prévu
pour un lot séparé. Aucun moteur, application principale, dépendance ni version du projet
modifié.

Limite acceptée du correctif minimal : si une nouvelle alerte arrive entre une coupure après
succès réseau et la reprise Bluesky, le lot a changé de texte ; `getRecord` détecte
l'enregistrement différent sous la même clé et `RefusDefinitif` bloque la reprise
automatique. X reste également bloqué sur `en_cours`. Le lot n'est ni dupliqué ni écrasé ;
une réconciliation manuelle est nécessaire. L'identité de lot persistante (option robuste du
cadrage SOC-05) a ensuite été implémentée par SOC-05b ci-dessous ; le blocage X en l'absence
d'idempotence reste volontaire. Une panne d'écriture après succès réseau remonte l'`OSError`
et laisse la clé de tête `en_cours`, sans clé `publie`.

## SOC-05b — identité de lot persistante pour les alertes (29 décembre 2026)

Avant l'appel réseau d'un lot d'alertes, l'entrée de sa clé de tête mémorise désormais
l'ordre complet des clés (`cles_lot`) et le texte exact (`texte_lot`). Un succès marque
toutes les clés `publie` dans une seule écriture puis retire ces métadonnées. Après une
coupure ou une réponse incertaine, `_lot_alerte_en_suspens` retrouve ce lot et Bluesky
rejoue exactement le texte mémorisé sous la même clé ; `getRecord` vérifie l'identité et le
lot est marqué `publie`. Les alertes arrivées entre-temps sont traitées dans un lot séparé.
Un refus définitif marque tout le lot `echec` et efface les métadonnées. X conserve le refus
automatique d'un lot `en_cours`/`incertain` : sans idempotence côté X, une vérification
manuelle reste nécessaire.

Le test de coupure après succès puis nouvelle alerte avant reprise est ajouté ; le test
d'échec partiel existant est adapté pour vérifier que Bluesky rejoue d'abord A,B puis publie
C séparément. La variante X vérifie qu'un lot X suspendu reste bloqué et ne publie pas une
nouvelle alerte tant que l'issue est incertaine. Les trois tests ciblés échouent sur `main`
(**3 failed**) et passent après correction. Suite complète : **287 passed** (`84.74 s`,
Chromium inclus) ; Ruff propre ; politique des dépendances **26 passed** ; build via
`python -m build --no-isolation` réussi avec l'avertissement `project.license` déjà prévu
pour un lot séparé. Aucun moteur, application principale, dépendance ni version du projet
modifié.


## SOC-06 — verrous de build et de développement (28 décembre 2026)

Le backend est épinglé à `setuptools==84.2.1`, et les extras de développement à
`packaging==26.4`, `pytest==9.2.0` et `ruff==0.17.6`. `nh3==0.3.8` et la version du projet
`1.0.0` restent inchangés. `requirements-build.in` alimente son verrou haché avec `build==1.6.1`,
`setuptools==84.2.1` et `wheel==0.48.0` ; `requirements-ci.in` contient les dépendances
d'exécution et de test.

Les deux verrous sont générés avec pip-tools 7.7.0, `--upgrade`, `--generate-hashes` et les
cibles `win_amd64` et `manylinux_2_17_x86_64`. Ce choix force la résolution complète : sans
`--upgrade`, pip-tools a conservé l'ancienne empreinte Linux de Ruff au lieu d'ajouter la
roue Windows. PEP 517 ne permet pas de mettre une empreinte dans `build-system.requires` ;
la CI installe donc le verrou build avec `--require-hashes` et lance
`python -m build --no-isolation`. Aucun résultat bit à bit identique n'est promis.

`tests/test_dependency_policy.py` vérifie les sources `.in`, les opérateurs `==` exacts dans
les métadonnées et les sources, ainsi qu'une empreinte SHA-256 sur chaque entrée des deux
verrous. Il refuse les doublons nom/version, les empreintes commentées ou invalides, options
d'installation, exigences éditables ou URL, lignes indentées inattendues, extras et marqueurs
d'environnement. Il ne calcule pas la fermeture transitive et n'écarte pas une entrée
supplémentaire syntaxiquement valide ; l'installation CI par `pip install --require-hashes`
reste un contrôle distinct.

Lors du renforcement, le test ciblé a réellement échoué avant le correctif (`15 failed, 2
passed`), notamment sur les empreintes commentées, entrées transitives non hachées, doublons,
options, editables, indentation et extras/marqueurs. Après le correctif et les cas source
ajoutés, il passe (`26 passed`). Dans un environnement Windows neuf, Python 3.12.14, installé
depuis les deux verrous avec `--require-hashes` (et `packaging==26.4` confirmé) : suite complète
**199 passed** (`51.26s`), Ruff propre et `python -m build --no-isolation` réussi.
Le build conserve l'avertissement de dépréciation `project.license`, prévu pour un lot séparé.
La revue locale à quatre regards reste en attente de l'équipe interne ; cette entrée n'en
prétend pas l'achèvement.

## SOC-07 — outils de sécurité déterministes (28 décembre 2026)

La PR 2 contient Bandit `1.9.4` et OSV-Scanner `v2.8.1` seulement. Le verrou Bandit est généré
avec pip-tools `7.7.0`, Python 3.12 et les cibles `manylinux_2_34_x86_64` /
`manylinux_2_17_x86_64`, avec SHA-256. La régénération documentée dans le README est :
`python -m piptools compile --quiet --upgrade --resolver=backtracking --generate-hashes
--allow-unsafe --strip-extras --no-emit-index-url --no-emit-trusted-host --pip-args
'--platform manylinux_2_34_x86_64 --platform manylinux_2_17_x86_64 --python-version 3.12
--implementation cp --abi cp312' -o requirements-security.lock requirements-security.in`.
`pip download --require-hashes --only-binary=:all:` a accepté les huit paquets du verrou pour
Linux x86_64 / CPython 3.12.

Les quatre décisions Bandit sont :

1. **B324 accepté et corrigé.** Le SHA-1 ne fabrique qu'une ancre DOM, pas une preuve
   cryptographique. `usedforsecurity=False` conserve le digest. Le test de compatibilité exige
   exactement `alerte-lien-93e1b60743` pour le même identifiant malformé.
2. **B101 accepté et corrigé.** L'assertion est remplacée par un contrôle `None` explicite dans
   le même `try`, avant l'appel Bluesky. Le test exécute `_executer_publication` avec une vraie
   `Composition` sous `python -O`; si les identifiants ont disparu, l'état reste `incertain` et
   la fonction de publication n'est pas appelée. Le chemin nominal ne change pas.
3. **B608 accepté autrement.** Une seule annotation `# nosec B608` couvre la ligne de la
   requête : la f-string assemble uniquement le nombre nécessaire de marqueurs `?`, et `cves`
   est fourni séparément comme paramètres liés. Le code adjacent explique la justification.
4. **B404/B603/B607 acceptés autrement.** Les annotations sont limitées à l'import
   `subprocess` (`B404`) et à l'appel interne `git` (`B603 B607`). L'appel passe un tableau
   d'arguments, `shell=False`, un délai et `_environnement_git()` qui retire
   `SECD_SOCIAL_*`. Aucune exclusion globale ni `# nosec` sans identifiant n'est ajouté.

Le verrou initial qui associait Semgrep `1.190.0` à Bandit est conservé sur la branche locale
non poussée `soc-07-semgrep-pending` (`d7c0ade8eaf845f20b6b6fab59b33aa90e2a9b12`), avec son
job et la récupération des règles au commit
`bcee624f7732fd29d7fea9a3256a4aa9d3a9bbe3`. OSV-Scanner `v2.8.1` y a trouvé sept vulnérabilités
dans `mcp==1.29.0` (cinq) et `wcmatch==8.5.2` (deux). Aucune exception n'est autorisée : Semgrep
et ces dépendances sont entièrement absents de la PR 2. Les constats Semgrep `regex_dos` ne sont
pas traités dans ce lot. La licence des règles (`Semgrep Rules License v1.0`) interdit leur
redistribution ; elles ne sont pas copiées dans le dépôt.

OSV-Scanner est téléchargé depuis la release officielle et vérifié par SHA-256
`57f5f728d1d2e5fe74c38e9e900d3ce707316b206360cfc3a798eb997d183b1f`. Le job copie et scanne
tous les `requirements-*.lock` sans exception ni fichier d'exclusion. Il consulte la base OSV
en ligne ; Bandit tourne localement sur le code et n'utilise pas le réseau pendant le scan.
Les tests et Ruff restent sur Windows et Linux ; seuls Bandit et OSV tournent sous Linux en CI.
Aucune dépendance d'exécution, aucun comportement nominal ni version du projet ne change.

**Résultats locaux observés :** avant correctif, `python -m pytest -q
tests/test_cli.py::test_identifiants_absents_restent_refuses_sous_python_optimise` échouait :
`python -O` supprimait l'assertion et le vrai chemin levait `TypeError`. Après correctif, le test
fait partie des **39 passed** (`18.48s`) avec
`python -m pytest -q --capture=sys --tb=short --basetemp=/mnt/d/temp/social-pr2-target-sys
tests/test_cli.py tests/test_dependency_policy.py`. La suite complète a donné **200 passed**
(`95.66s`) avec `python -m pytest -q --capture=sys --tb=short
--basetemp=/mnt/d/temp/social-pr2-full-sys`. Les deux commandes locales utilisaient WSL /
Python `3.14.4` sur `/mnt/d`; la capture fd par défaut a échoué dans ce montage avec
`FileNotFoundError` du fichier temporaire de capture, d'où `--capture=sys`. La CI reste le
contrôle du comportement standard sous Python 3.12 et capture par défaut.

`python -m ruff check src tests conftest.py` est propre ; `python -m build --no-isolation`
réussit et émet encore l'avertissement de dépréciation `project.license` (lot PEP 639 séparé).
Bandit `1.9.4` sous WSL / Python `3.14.4` ne trouve aucun constat et rapporte quatre
suppressions ciblées (`B608`, `B404`, `B603`, `B607`) ; il émet l'avertissement non bloquant
`nosec encountered (B608), but no failed test ... line 225`. OSV-Scanner `2.8.1` ne trouve
aucun constat sur les trois verrous, soit 6 + 8 + 8 paquets. Gitleaks `8.30.1` ne trouve aucun
secret dans l'arbre de travail ni dans l'historique analysé.

**CI GitHub vérifiée :** le run `52376280523`, pour le commit
`a2d11fe2d32574cf69e8d674d29d04ea5e50c26b`, termine avec succès. Les durées observées sont
11 s pour `Security tools (Linux)`, 20 s pour `Tests (ubuntu-22.04)` et 45 s pour
`Tests (windows-2022)`. Les trois jobs couvrent les verrous, le build et la suite avec sa
capture par défaut, Ruff, Bandit et OSV-Scanner sous Python 3.12.

## SOC-08 — vérification CSP réelle dans Chromium (28 décembre 2026)

Playwright `1.66.1` est épinglé dans l'extra `dev` et `requirements-ci.in`, avec empreintes
SHA-256 dans `requirements-ci.lock`. Cette version installe Chromium revision `v1260`
(Chrome for Testing `161.0.8219.4`). La CI Windows et Ubuntu 22.04 installe cette révision
depuis Playwright ; sous Linux, `playwright install --with-deps chromium` installe via apt
les paquets système manquants. L'image fournit l'OS et des paquets de base ; les logs CI ont
montré 9 paquets installés et 3 mis à jour, avec accès aux dépôts Ubuntu en plus du CDN
Playwright.

Le binaire du navigateur n'a pas d'empreinte SHA-256 indépendante. Ce risque résiduel de
chaîne d'approvisionnement est accepté pour la CI : le runner GitHub est éphémère, aucun
secret applicatif ne lui est fourni, le jeton du job est limité à `contents: read` et aucun
droit d'écriture n'est accordé. La version Playwright et sa révision identifient le navigateur,
mais ne constituent pas une vérification cryptographique indépendante de ses octets.

`tests/test_page_csp_browser.py` sert la sortie réelle de `page.produire_page()` sur
`127.0.0.1`, puis injecte après génération un script inline, un gestionnaire `onclick` et une
image depuis une origine interdite. Chromium a effectivement émis `securitypolicyviolation`
avec `script-src-elem`, `script-src-attr` et `img-src`. Le test navigateur vérifie les
directives exercées ; le test statique compare l'ensemble exact des directives et leurs
valeurs. Il vérifie aussi que le style inline est appliqué, que l'image interdite ne charge
pas et qu'un logo de la liste CSP charge.
Toutes les requêtes du navigateur sont interceptées : le contenu du logo est fourni localement
en SVG, et toute autre sortie réseau est enregistrée puis bloquée. L'installation Playwright
télécharge le navigateur depuis son CDN ; l'installation des paquets Linux via apt peut
également joindre les dépôts Ubuntu. L'exécution du test ne sort pas de la boucle locale. La
suite compte désormais 201 tests. Ce changement ajoute uniquement une dépendance et une
vérification de développement ; pages, dépendances d'exécution et version du projet restent
inchangées.

## Reconstruction des pages et ouverture publique (29 décembre 2026)

- Les pages publiées du 19 au 25 décembre et l'exemple versionné du 19 ont été reconstruits
  avec le code courant, puis complétés par les pages du 26 au 29. La branche `gh-pages` du
  dépôt public `itsanewborn-GIT/SecDailyBrief` repart d'un historique propre ; `main` n'est
  pas modifié par la publication des pages.
- Les rapports sources du 19 au 22 ne sont plus dans l'archive de rétention de sept jours.
  Les données des cartes et le rapport complet ont été relus dans les pages publiées
  d'origine, puis le rendu a été refait par `page.produire_page`, avec les textes calculés par
  `cli._compositions`. Les dates du 23 au 29 viennent des archives locales.
- La page du 23 publiée auparavant contenait un rapport complet « LOCAL PREVIEW — NOTHING
  SENT » (750 items) alors que sa partie compacte annonçait déjà 801 items. La reconstruction
  depuis l'archive remplace ce rapport par le rapport réellement envoyé, cohérent avec les
  compteurs et les cartes de la page.
- Les liens de l'ancien compte `Hormerty` dans les rapports historiques sont ramenés vers
  `itsanewborn-GIT` et `itsanewborn-git.github.io`. Les images et liens de partage des pages
  reconstruites pointent donc vers les nouveaux dépôts publics.
- Contrôles de conservation : le texte visible du 22 est identique ; le 19, le 20 et le 21
  ne diffèrent que par le bloc « Immediate alerts today » vide ajouté par le code courant ;
  le 24 et le 25 ont la même section d'alertes et le même rapport complet, avec seulement le
  lien vers le jour suivant dans la bannière d'archive. Les 11 pages portent la CSP courante,
  aucun schéma actif (`javascript:`, `data:`, `vbscript:`) n'est accepté et aucun ancien nom
  de compte ne subsiste hors des origines de logos autorisées par la CSP.
- Les pages sont vérifiées dans Chromium par `tests/test_page_csp_browser.py` ; la
  vérification de migration contrôle en plus les 11 pages et l'index. Aucune publication
  Bluesky ou X n'a été déclenchée.

## Discord et Telegram comme canaux de publication (29 décembre 2026)

Demande de l'utilisateur : « Il manque Discord et Telegram dans Social » et « Les 2 »,
avec le partage du mail « Partager sur » suivi des quatre logos X, Bluesky, Discord et
Telegram. Le partage du mail était déjà conforme dans le moteur épinglé : le pied
« Partager sur » contient les quatre images cliquables (tests ciblés du moteur verts,
`test_le_mail_html_porte_partager_sur_avec_les_logos_et_les_liens_d_intention` et
`test_le_logo_discord_ouvre_le_client_web_sans_pretendre_a_un_intent`). Le travail a
porté sur le dépôt social : Discord et Telegram sont désormais des réseaux de
publication, pour le post quotidien comme pour les alertes.

### 1. Réseau

- **Discord** : `discord_api.valider_webhook` n'accepte que
  `https://discord.com/api/webhooks/<identifiant>/<jeton>`, avec hôte, schéma et chemin
  stricts, sans port, identifiants dans l'URL, requête ni fragment. Le client ajoute
  `wait=true` pour obtenir l'identifiant du message. Toute autre destination est
  refusée avant transport.
- **Telegram** : origine fixe `https://api.telegram.org`, chemin construit avec un jeton
  validé (`<chiffres>:<20 caractères au moins>`), conversation numérique ou
  `@nom_canal`. Le jeton ne sort jamais dans un message, un journal ou l'état.
- Les deux clients passent par `http_borne.requete` : HTTPS obligatoire, redirections
  refusées, réponse bornée à 1 Mio, délai de 30 s. Aucun nouveau transport.

### 2. Secrets

- Variables d'environnement uniquement : `SECD_SOCIAL_DISCORD_WEBHOOK`,
  `SECD_SOCIAL_TELEGRAM_TOKEN` et `SECD_SOCIAL_TELEGRAM_CHAT`. Aucune valeur sur la ligne
  de commande, dans l'état, dans les pages ou dans un fichier suivi. Le modèle
  `outils/secrets.exemple.cmd` les documente à vide.
- Un webhook Discord et un jeton Telegram sont des secrets : l'URL du webhook et le
  jeton dans le chemin Telegram ne sont jamais recopiés dans une erreur. Les messages
  d'échec ne contiennent que le service et un statut HTTP court.
- Les tests utilisent des valeurs factices et vérifient l'absence de ces valeurs dans
  l'état et dans les erreurs.

### 3. Bornes

| Borne | Valeur | Justification |
|---|---|---|
| Limite Discord | 2 000 unités UTF-16 | limite de contenu d'un message Discord ; `longueur_utf16` est conservatrice (un caractère hors plan de base compte deux unités). |
| Limite Telegram | 4 096 unités UTF-16 | limite de `sendMessage` ; même mesure conservatrice. |
| Réponse HTTP | 1 Mio | plafond commun de `http_borne`, réponse Discord/Telegram de quelques centaines d'octets. |
| Délai | 30 s | délai commun de `http_borne`. |

Les textes du quotidien sont composés par `redaction._composer` avec les limites
Discord et Telegram ; les lots d'alertes passent par `alertes.composer_lot`, qui utilise
`redaction.mesure_limite(reseau)` et peut donc placer davantage d'alertes dans un
message Discord ou Telegram. Chaque client revérifie la limite avant le transport.

### 4. Validation

- Texte vide, non encodable en UTF-8 ou hors limite : `RefusDefinitif` avant tout appel.
- URL de webhook Discord et couple jeton/conversation Telegram validés avant l'appel ;
  un 4xx est un `RefusDefinitif`, un 5xx, une panne de transport ou une réponse 200
  illisible après envoi est une `IssueIncertaine`.
- Les succès attendus sont 200 avec un identifiant de message (Discord avec
  `wait=true` ; Telegram avec `ok: true` et `message_id` entier) ; Discord accepte aussi
  204. Discord envoie `allowed_mentions: {"parse": []}`, Telegram n'active aucun
  `parse_mode`.

### 5. Persistance

- L'état reste `state/publications.json`, par jour (ou clé d'alerte) et par réseau. Les
  nouveaux champs sont `id` (identifiant du message Discord ou de Telegram) ; aucun
  secret n'y entre.
- Discord et Telegram n'offrent pas de clé d'idempotence côté service : seuls Bluesky
  bénéficie de `reprise_idempotente=True`. Un état `en_cours` ou `incertain` interdit
  tout renvoi automatique pour les deux nouveaux canaux, comme pour X.

### 6. Chemins d'échec

- Une configuration absente est refusée par la CLI (code 2) avant toute écriture d'état.
  Une destination invalide est un refus définitif (`echec`), retentable après correction.
- Une configuration **Telegram partielle** (une seule des deux variables) est refusée avant
  toute écriture d'état pour `alertes`, `quotidien` et `publier --reseau telegram`. Les
  clés d'alerte ne sont pas mémorisées ; elles restent publiables après correction, et le
  message nomme la variable manquante.
- Un refus 4xx laisse `echec` ; une panne de transport, un 5xx ou une réponse illisible
  après envoi laisse `incertain` et interdit le renvoi automatique.
- Les alertes suivent le même chemin que X : un canal en échec ou incertain laisse les
  clés non mémorisées et n'empêche pas les autres réseaux configurés de publier.
- Aucun envoi réel n'a été fait. Les tâches `SecDailyBrief-social-Jour` et
  `SecDailyBrief-social-Alerte` restent **Disabled**.

### Vérification

La suite sociale complète passe : **341 tests**, Ruff vert. Les tests dédiés couvrent la
validation des URL et jetons, les limites UTF-16, les secrets absents de l'état et des
erreurs, les issues incertaines sans renvoi, les lots d'alertes et le quotidien sur les
deux canaux.

## Retrait du logo Discord du pied de partage (29 décembre 2026)

- Le propriétaire a demandé, dans le doute sur les conditions de marque, de remplacer le
  logo Discord par le texte **Discord**. Le logo n'est plus référencé par le pied
  `Partager sur`, ni admis par `LOGOS_PARTAGE` / la CSP des pages Social ; `discord.png`
  reste sur `gh-pages` pour les anciens mails déjà envoyés et les pages déjà publiées.
- Les logos X, Bluesky et Telegram restent utilisés ; voir `docs/LOGOS.md` pour leur
  provenance et les conditions de marque publiées par chaque plateforme.
