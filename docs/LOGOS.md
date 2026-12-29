# Logos du pied de mail « Partager sur »

Les quatre logos sont hébergés sur la branche `gh-pages` du dépôt public
`itsanewborn-GIT/SecDailyBrief`, sous `social/logos/`. Le moteur les référence par leur
URL :
`https://itsanewborn-git.github.io/SecDailyBrief/social/logos/{x,bluesky,telegram,discord}.png`.
La CSP accepte aussi l'ancienne origine `hormerty.github.io` pour les pages historiques ;
les pages reconstruites le 29 décembre 2026 pointent vers la nouvelle origine.

| Clé | Fichier source (Wikimedia Commons) | Licence déclarée | Auteur |
|---|---|---|---|
| `x` | [File:X logo 2023.svg](https://commons.wikimedia.org/wiki/File:X_logo_2023.svg) | Public domain | Sawyer Merritt (X) |
| `bluesky` | [File:Bluesky Logo.svg](https://commons.wikimedia.org/wiki/File:Bluesky_Logo.svg) | Public domain | Eric Bailey |
| `telegram` | [File:Telegram logo.svg](https://commons.wikimedia.org/wiki/File:Telegram_logo.svg) | Public domain | Telegram Messenger LLP |
| `discord` | Archive officielle « Discord Symbol Color — Discord-Symbol-Blurple » sur [discord.com/branding](https://discord.com/branding) | Marque de Discord Inc. — usage nominatif seulement | Discord Inc. |

- Images téléchargées en vignettes PNG de 120 px de large (x : 120×109, bluesky :
  120×106, telegram : 120×120). Les originaux SVG et les pages de licence sont sur
  Commons ; le JSON de provenance complet est dans
  `site/social/logos-sources.json` (non versionné) et publié sous
  `social/logos/sources.json`.
- `discord.png` (120×120, 6 828 octets, SHA-256
  `5ab2562c338b17d6d3e36dbb6f3af136d6267499b670c731456eb4cab46958ed`) vient du PNG
  officiel de l'archive bleue Discord
  `a736b95923ddbc155e828651c92471292e40727655d770a06cec89c48ba0b41f.zip`, redimensionné
  puis centré sur un canevas transparent ; il n'est pas sous licence libre. La
  provenance et le traitement sont aussi dans `social/logos/sources.json`.
- Les marques restent la propriété de leurs titulaires ; elles ne servent ici qu'à
  désigner le service vers lequel mène le lien de partage.
- Dans le HTML du mail, chaque logo est une image de 20×20 (`alt` = X, Bluesky,
  Telegram, Discord), enveloppée dans le lien de partage du réseau. Discord n'a pas de
  web intent prérempli : son lien ouvre `https://discord.com/app`, le message est collé
  par le lecteur. Les clients de messagerie
  qui bloquent les images distantes par défaut afficheront le texte alternatif ; le
  lien reste cliquable.
- Le JSON de provenance complet est aussi publié sous `social/logos/sources.json`. Les
  fichiers sont republiés sur la branche `gh-pages` reconstruite le 29 décembre 2026 ; le
  clone local de publication est `D:\Security Code GitHub\SecDailyBrief-pages`.
